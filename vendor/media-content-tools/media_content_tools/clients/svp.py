import logging
import requests

from cachetools.func import ttl_cache
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Iterable, NamedTuple

from .commons import get_by_ids_generic, init_cache, check_datetime_order
from media_content_tools.assets import Video, parse_video
from media_content_tools.utils import _parallel_requests_with_nones, _dict_query, _single_request


logger = logging.getLogger(__name__)


class SortingEntry(NamedTuple):
    field: str  # created, updated, or published
    descending: bool = False

    def __str__(self):
        return ('' if self.descending else '-') + self.field


def get_transcripts(resps_json: List[Dict],
                    n_retries: int = 3,
                    auth: Optional[str] = None):
    urls = [_dict_query(resp_json, ['additional', 'metadata', 'transcript']) for resp_json in resps_json]
    return _parallel_requests_with_nones(urls, n_retries, auth)


class SVPAPIClient:

    def __init__(self,
                 public_key: str,
                 base_url: str = "http://svp.vg.no",
                 svp_provider: str = "vgtv",
                 cache_dir: Optional[Path] = Path(".svp_cache"),
                 prefetch_dates: Optional[Tuple[datetime, datetime]] = None):

        self._svp_api_url = base_url
        self._svp_api_auth = public_key
        self._svp_provider = svp_provider
        self._cache = init_cache(cache_dir, prefetch_dates, self.get_all) if cache_dir is not None else None

    # Additional fields to be retrieved
    additional_fields = ['tags', 'metadata', 'nextAsset', 'settings']

    def get_all(self, from_date: Optional[datetime] = None, to_date: Optional[datetime] = None,
                show_all: bool = False) -> List[Video]:
        """
        Retrieve all videos (within given dates).
        :param from_date: earliest creation date for fetched videos. Pass `None` to ignore the bottom restriction.
        :param to_date: latest creation date for fetched videos. Pass `None` to ignore the top restriction.
        :param show_all: Flag whether to show all assets or only those where "showInNewest" is True
        :return: list of videos.
        """
        videos = self.get_all_json(from_date, to_date, show_all)
        transcripts = get_transcripts(videos)
        assets = [parse_video(asset, video) for asset, video in zip(videos, transcripts)]
        self._cache.update(assets)
        return assets

    def get_all_json(self, from_date: Optional[datetime] = None, to_date: Optional[datetime] = None,
                     show_all: bool = False) -> List[Dict]:
        """
        Retrieve all videos (within given dates).
        :param from_date: earliest creation date for fetched videos. Pass `None` to ignore the bottom restriction.
        :param to_date: latest creation date for fetched videos. Pass `None` to ignore the top restriction.
        :param show_all: Flag whether to show all assets or only those where "showInNewest" is True
        :return: list of videos.
        """
        return list(self.get_all_json_iterable(from_date, to_date, show_all=show_all))

    def get_all_json_iterable(self, from_date: Optional[datetime] = None, to_date: Optional[datetime] = None,
                              sorting: Optional[List[SortingEntry]] = None, page_size: int = 100,
                              max_assets: int = 1000000, show_all: bool = False) \
            -> Iterable[Dict]:
        """
        Return all videos (within given dates).

        Since this method yields an iterable, we should not cache it (caching means adding things to memory,
        which we don't want to do if we are  returning an iterable).

        :param from_date: earliest creation date for fetched videos. Pass `None` to ignore the bottom restriction.
        :param to_date: latest creation date for fetched videos. Pass `None` to ignore the top restriction.
        :param sorting: an ordered sequence of entries (field name + asc/desc) defining the videos' sorting.
        :param page_size: how many assets to query at once.
        :param max_assets: sets restriction on the total number of assets to yield at most.
        :param show_all: Flag whether to show all assets or only those where "showInNewest" is True
        :return: list of videos.
        """

        if sorting is None:
            sorting = [SortingEntry("created", False)]

        url_base = f"{self._svp_api_url}/svp/api/v1/{self._svp_provider}/assets" \
                   f"?appName={self._svp_api_auth}" \
                   f"&showAll={show_all}" \
                   f"&sort={ '|'.join([str(entry) for entry in sorting]) }" \
                   '&filter=streamType::vod|status::active' \
                   f"&additional={ '|'.join(SVPAPIClient.additional_fields) }"

        if from_date is not None:
            url_base = f"{url_base}&after={int(from_date.timestamp())}"
        if to_date is not None:
            url_base = f"{url_base}&before={int(to_date.timestamp())}"

        if from_date is not None and to_date is not None:
            check_datetime_order(from_date, to_date)

        # First a single request to get the first page and the total number of pages.
        resp = requests.get(f"{url_base}&limit={min(page_size, max_assets)}").json()
        assets = resp.get('_embedded').get('assets')
        for asset in assets:
            max_assets -= 1
            yield asset

        page = 1
        while max_assets > 0 and resp['_links'].get("next") is not None:
            # Get the rest
            page += 1
            resp = requests.get(f"{url_base}&page={page}&limit={page_size}").json()
            for asset in resp.get('_embedded').get('assets'):
                max_assets -= 1
                yield asset
                if max_assets < 1:
                    break

    def get_by_ids(self, ids: List[int], retries: int = 3) -> List[Video]:
        """
        Return assets for given ids.

        Cached method.

        :param ids: list of asset ids.
        :param retries: number of api call retries.
        :return: list of assets.
        """

        if self._cache is None:
            return [asset for asset in self._get_by_ids(ids, retries)]

        # We use `entities` to avoid race conditions with the cache.
        entities = {entity_id: self._cache[entity_id] for entity_id in ids if entity_id in self._cache}
        out_of_cache_asset_ids = [asset_id for asset_id in ids if asset_id not in entities]
        if out_of_cache_asset_ids:
            new_assets = self._get_by_ids(out_of_cache_asset_ids, retries)
            self._cache.update(new_assets)
            entities.update({e.id: e for e in new_assets})

        return [entities[asset_id] for asset_id in ids if asset_id in entities]

    def _get_by_ids(self, ids: List[int], n_retries: int) -> List[Video]:
        """
        Get Videos based on IDs from the SVP API. Internal method which is not cached.
        :param ids: list of asset ids.
        :param n_retries: number of api call retries
        :return: list of Videos
        """
        base_url = f"{self._svp_api_url}/svp/api/v1/{self._svp_provider}/assets/{{}}?appName={self._svp_api_auth}" \
                   f"&additional={ '|'.join(SVPAPIClient.additional_fields) }"
        videos = get_by_ids_generic(base_url, ids, n_retries)
        transcripts = get_transcripts(videos)
        return [parse_video(video, transcript) for video, transcript in zip(videos, transcripts)]

    @ttl_cache(1, 600)
    def get_earliest(self) -> Video:
        """
        Return the earliest created video.
        :return: the video.
        """
        assets = list(self.get_all_json_iterable(max_assets=1))
        transcripts = get_transcripts(assets)
        return parse_video(assets[0], transcripts[0])

    @ttl_cache(1, 600)
    def list_available_providers(self) -> List[str]:
        """
        Return a list of all providers supported by the API
        :return: list of available providers
        """
        base_url = f"{self._svp_api_url}/svp/api/v1/?appName={self._svp_api_auth}"
        resp = _single_request(base_url)
        return [x['id'] for x in resp.json().get('_embedded', {}).get('providers', [])]

    def get_non_active(self, from_date: Optional[datetime] = None, to_date: Optional[datetime] = None) -> List[Video]:
        """
        Retrieve all videos (within given dates).

        Since we do not know the IDs here, we don't use our cache for this.

        :param from_date: earliest creation date for fetched videos. Pass `None` to ignore the bottom restriction.
        :param to_date: latest creation date for fetched videos. Pass `None` to ignore the top restriction.
        :return: list of videos.
        """
        videos = self.get_non_active_json(from_date, to_date)
        transcripts = get_transcripts(videos)
        assets = [parse_video(asset, video) for asset, video in zip(videos, transcripts)]
        self._cache.update(assets)
        return assets

    def get_non_active_json(self, from_date: Optional[datetime] = None, to_date: Optional[datetime] = None) \
            -> List[Dict]:
        """
        Retrieve all non-active videos (within given dates).
        :param from_date: earliest creation date for fetched videos. Pass `None` to ignore the bottom restriction.
        :param to_date: latest creation date for fetched videos. Pass `None` to ignore the top restriction.
        :return: list of videos.
        """
        return list(self.get_non_active_json_iterable(from_date, to_date))

    def get_non_active_json_iterable(self, from_date: Optional[datetime] = None, to_date: Optional[datetime] = None,
                                     sorting: Optional[List[SortingEntry]] = None, page_size: int = 100,
                                     max_assets: int = 1000000) -> Iterable[Dict]:
        """
        Return iterable of non-active assets.

        Non-active assets are assets where the status is not `active`, such as `draft` or `inactive`.

        :param from_date: earliest creation date for fetched videos. Pass `None` to ignore the bottom restriction.
        :param to_date: latest creation date for fetched videos. Pass `None` to ignore the top restriction.
        :param sorting: an ordered sequence of entries (field name + asc/desc) defining the videos' sorting.
        :param page_size: how many assets to query at once.
        :param max_assets: sets restriction on the total number of assets to yield at most.
        :return: Iterable dict-representation of Videos.
        """
        if sorting is None:
            sorting = [SortingEntry("created", False)]

        url_base = f"{self._svp_api_url}/svp/api/v1/{self._svp_provider}/search" \
                   f"?appName={self._svp_api_auth}" \
                   f"&sort={ '|'.join([str(entry) for entry in sorting]) }" \
                   '&filter=status<>active' \
                   f"&additional={ '|'.join(SVPAPIClient.additional_fields) }"

        if from_date is not None:
            url_base = f"{url_base}&after={int(from_date.timestamp())}"
        if to_date is not None:
            url_base = f"{url_base}&before={int(to_date.timestamp())}"

        if from_date is not None and to_date is not None:
            check_datetime_order(from_date, to_date)

        # First a single request to get the first page and the total number of pages.
        resp = requests.get(f"{url_base}&limit={min(page_size, max_assets)}").json()
        assets = resp.get('_embedded').get('assets')
        for asset in assets:
            max_assets -= 1
            yield asset

        page = 1
        # FIXME: Remove once bug gone in SVP API: https://github.schibsted.io/mpt-data/ml/issues/435
        while max_assets > 0 and \
                (resp['_links'].get("next") is not None and len(resp.get("_embedded").get('assets')) != 0):
            # Get the rest
            page += 1
            resp = requests.get(f"{url_base}&page={page}&limit={page_size}").json()
            for asset in resp.get('_embedded').get('assets'):
                max_assets -= 1
                yield asset
                if max_assets < 1:
                    break
