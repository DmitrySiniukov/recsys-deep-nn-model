import logging
import math
import requests

from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Tuple, Union

from .commons import init_cache, get_by_ids_generic, check_datetime_order
from media_content_tools.assets import Article, Section, Tag, parse_article, parse_tag, parse_section
from media_content_tools.utils import _parallel_requests

logger = logging.getLogger(__name__)


class CAPIClient:
    def __init__(self,
                 username: str,
                 password: str,
                 provider: str,
                 base_url: str = "https://content.api.plan3.se",
                 cache_dir: Optional[Path] = Path(".capi_cache"),
                 prefetch_dates: Optional[Tuple[datetime, datetime]] = None):

        self._capi_url = base_url
        self._capi_auth = (username, password)
        self._provider = provider
        self._ignored_article_ids = set()
        self._ignored_tag_ids = set()
        self._ignored_section_ids = set()
        if cache_dir is not None:
            article_cache_dir = cache_dir / "articles" / provider
            tag_cache_dir = cache_dir / "tags" / provider
            section_cache_dir = cache_dir / "section" / provider

            self._cache = init_cache(article_cache_dir, prefetch_dates, self._get_all_safe)
            self._tag_cache = init_cache(tag_cache_dir)
            self._section_cache = init_cache(section_cache_dir)
        else:
            self._cache = None
            self._tag_cache = None
            self._section_cache = None

    def get_all(self, from_date: datetime, to_date: datetime) -> List[Article]:
        """
        Retrieve all articles within given dates.

        Since we do not know the IDs here, we don't use our cache for this.

        :param from_date: earliest publishing date for fetched articles.
        :param to_date: latest publishing date for fetched articles.
        :return: list of articles.
        """

        seconds_lag = 10
        to_date_bounded = self.get_bounded_date(to_date, seconds_lag)
        check_datetime_order(from_date, to_date_bounded)

        new_articles = self._get_all_safe(from_date, to_date_bounded)

        if self._cache is not None:
            self._cache.update(new_articles, (from_date, to_date_bounded))

        return new_articles

    @staticmethod
    def get_bounded_date(date_time: datetime, seconds_lag: int) -> datetime:
        """Truncate a datetime so that it is not greater than `seconds_lag` before the current time"""
        now = datetime.now(tz=date_time.tzinfo) - timedelta(seconds=seconds_lag)

        if now < date_time:
            logger.warning(f"The given date is in the future, truncating to {now}")

        date_time_bounded = min((date_time, now))
        return date_time_bounded

    def _get_all_safe(self, from_date: datetime, to_date: datetime) -> List[Article]:
        # Note: Currently CNP CAPI doesn't support accessing pages of results after a total of 10000 results.
        # We heuristically assume that a maximum of 15 days date range will fit this constraint and split it
        # up into several calls to function doing the actual api calls.
        dates = [from_date]
        while dates[-1] < to_date:
            d = dates[-1]
            dates.append(d + timedelta(days=15))
        dates[-1] = to_date

        return [article for d1, d2 in zip(dates, dates[1:]) for article in self._get_all(d1, d2)]

    def _get_all(self, from_date: datetime, to_date: datetime) -> List[Article]:
        page_size = 100

        url = f"{self._capi_url}/collections/v1/{self._provider}/articles?" \
              f"dateRange.gte={int(from_date.timestamp()*1000)}&" \
              f"dateRange.lte={int(to_date.timestamp()*1000)}&" \
              f"size={page_size}"

        # First a single request to get the first page and the total number of pages.
        resp = requests.get(url, auth=self._capi_auth)
        article_ids = {article["id"] for article in resp.json()["items"]}

        resp = resp.json()
        if resp["hits"]["from"] + resp["hits"]["size"] < resp["hits"]["total"]:
            # Get the rest in parallel.
            pages = range(2, int(math.ceil(resp["hits"]["total"] / page_size)) + 1)

            urls = [f"{url}&page={page}" for page in pages]
            resps = _parallel_requests(urls, auth=self._capi_auth)
            article_ids.update({article["id"] for resp in resps for article in resp.json()["items"]})

        return self.get_by_ids(list(article_ids), retries=3)

    def get_tags_by_id(self, ids, retries: int = 3) -> List[Tag]:
        return self.get_entities_by_id(ids, entity="tag", retries=retries)

    def get_sections_by_id(self, ids, retries: int = 3) -> List[Section]:
        return self.get_entities_by_id(ids, entity="section", retries=retries)

    def get_by_ids(self, ids: List[str], retries: int = 3) -> List[Article]:
        return self.get_entities_by_id(ids, entity="article", retries=retries)

    def get_entities_by_id(self,
                           ids: List[str],
                           entity: str,
                           retries: int = 3, ) -> List[Union[Tag, Section, Article]]:
        """Method for fetching tags or sections.
        Args:
            ids:        List of ids to fetch.
            retries:    Number of retries
            entity:     Type of entity to fetch. One of 'tag' or 'section'
        """
        entity_to_cache_map = {"tag": (self._tag_cache, self._ignored_tag_ids),
                               "section": (self._section_cache, self._ignored_section_ids),
                               "article": (self._cache, self._ignored_article_ids)}
        if entity not in entity_to_cache_map:
            raise ValueError(f"{entity} is not a valid entity. Please choose one of {entity_to_cache_map.keys()}")

        cache, ignored_ids = entity_to_cache_map.get(entity)

        ids = [ent_id for ent_id in ids if ent_id not in ignored_ids]

        # Remove any ids that should be ignored.
        if cache is None:
            return [ent for ent in self._get_entities_by_id(ids, retries, entity) if ent is not None]

        # We use `entities` to avoid race conditions with the cache.
        entities = {entity_id: cache[entity_id] for entity_id in ids if entity_id in cache}
        out_of_cache_ids = [ent_id for ent_id in ids if ent_id not in entities]
        if out_of_cache_ids:
            try:
                new_entities = self._get_entities_by_id(out_of_cache_ids, retries, entity=entity)
                cache.update(new_entities)
                entities.update({e.id: e for e in new_entities})
            except RuntimeError as err:
                logger.error("CAPIClient error: {}".format(err))

        return [entities[entity_id] for entity_id in ids if entity_id in entities]

    def _get_entities_by_id(self, ids: List[str], n_retries: int, entity) -> List[Article]:

        entity_to_parse_fn__map = {"tag": (parse_tag, self._ignored_tag_ids),
                                   "section": (parse_section, self._ignored_section_ids),
                                   "article": (parse_article, self._ignored_article_ids)}
        if entity not in entity_to_parse_fn__map:
            raise ValueError(f"{entity} is not a valid entity. Please choose one of {entity_to_parse_fn__map.keys()}")

        parse, ignored_ids = entity_to_parse_fn__map.get(entity)
        base_url = f"{self._capi_url}/entities/v1/{self._provider}/{entity}/{{}}"

        def error_handler(url):
            return self._get_by_ids_non_200_response_handler(url, ignored_ids)

        return [
            parse(entity) for entity in get_by_ids_generic(base_url, ids, n_retries, self._capi_auth, error_handler)
        ]

    @staticmethod
    def _get_by_ids_non_200_response_handler(url, ignored_ids):
        guilty_id = url.split("/")[-1]
        entity = url.split("/")[-2]
        logger.info(f"Adding {guilty_id} to ignored {entity} ids because it resulted in non 200 response.")
        ignored_ids.add(guilty_id)
