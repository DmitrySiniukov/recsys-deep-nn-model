import logging

from datetime import datetime
from pathlib import Path
from typing import Callable, List, Union, Optional, Tuple

from media_content_tools.cache import Cache
from media_content_tools.utils import _parallel_requests, _DATE_TIME_FORMAT

logger = logging.getLogger(__name__)


def get_by_ids_generic(base_url: str,
                       ids: List[Union[str, int]],
                       n_retries: int,
                       auth: Optional[Tuple[str, str]] = None,
                       non_200_handler: Callable = None):
    urls = [base_url.format(asset_id) for asset_id in ids]

    logger.debug(f"Making {len(urls)} requests for assets.")

    def response_handler(r):
        if r is None:
            return None
        if r.status_code == 200:
            return r.json()
        else:
            logger.warning(f"Request failed with code {r.status_code}")
            if non_200_handler is not None:
                non_200_handler(r.request.url)

    resps = [response_handler(resp) for resp in _parallel_requests(urls, auth)]

    return [resp for resp in resps if resp is not None]


def init_cache(cache_dir: Path,
               prefetch_dates: Optional[Tuple[datetime, datetime]] = None,
               get_all: Optional[Callable] = None) -> Cache:
    cache = Cache(cache_dir)

    with cache.write_lock():
        cache.load()

        if prefetch_dates is not None:
            if get_all is not None:
                date_from, date_to = prefetch_dates
                check_datetime_order(date_from, date_to)

                if not cache.cached_date_range(date_from, date_to):
                    logger.info(f"Fetching assets for "
                                f"{date_from.strftime(_DATE_TIME_FORMAT)} - {date_to.strftime(_DATE_TIME_FORMAT)}")
                    fetched_assets = get_all(date_from, date_to)
                    cache.update(fetched_assets, (date_from, date_to))
                    cache.write_state()
            else:
                logger.warning("No 'get_all' Callable provided. Unable to preload cache.")
        return cache


def check_datetime_order(from_date: datetime, to_date: datetime):
    if from_date > to_date:
        raise ValueError("Invalid date range.")
