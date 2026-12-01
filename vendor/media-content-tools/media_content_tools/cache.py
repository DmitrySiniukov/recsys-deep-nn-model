import atexit
import collections
import filelock
import logging
import pickle
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple, Union
from cachetools import TTLCache

from .assets import Article, Video


logger = logging.getLogger(__name__)

_DEFAULT_CACHE_DIR = Path('.capi_cache')
_date_range = collections.namedtuple("_date_range", "from_date, to_date")
_cache_state = collections.namedtuple("_cache_state", "date_range assets")
_cache_asset = Union[Article, Video]


def _pick_date(d1, d2, cmp):
    if d1 is None or d2 is None:
        return d1 or d2
    else:
        return cmp(d1, d2)


def _lowest_date(d1, d2):
    return _pick_date(d1, d2, min)


def _highest_date(d1, d2):
    return _pick_date(d1, d2, max)


class Cache:
    """Cache for CAPI or SVP content."""

    def __init__(self, cache_dir: Path, max_size: int=10000, ttl: int=300):
        self._cache_dir = cache_dir
        if not self._cache_dir.exists():
            self._cache_dir.mkdir(parents=True)
        self._assets_cache_path = self._cache_dir / "cache.pickle"
        self._assets_cache = TTLCache(max_size, ttl)
        self._guaranteed_date_range = None
        self._needs_cache_update = False

        def update_cache_file():
            if not self._needs_cache_update:
                return
            logger.info("Updating cache file with potential new assets.")
            with self.write_lock():
                assets = self._assets_cache
                date_range = self._guaranteed_date_range

                if self._assets_cache_path.exists():
                    with self._assets_cache_path.open(mode="rb") as f:
                        cache_content = pickle.load(f)
                        assets.update(cache_content.assets)
                        if date_range is not None:
                            date_range = _date_range(
                                _lowest_date(date_range.from_date, cache_content.date_range.from_date),
                                _highest_date(date_range.to_date, cache_content.date_range.to_date))

                with self._assets_cache_path.open("wb") as f:
                    pickle.dump(_cache_state(date_range=date_range, assets=assets), f)

        atexit.register(update_cache_file)

    def load(self) -> None:
        """Load cache file if it exists and sets current state."""
        if self._assets_cache_path.exists():
            logger.info("Loading existing cache file.")
            with self._assets_cache_path.open(mode="rb") as f:
                cache_content = pickle.load(f)
                self._assets_cache = cache_content.assets
                self._guaranteed_date_range = cache_content.date_range

    def write_lock(self):
        """Returns a lock context object for doing writes to the cache file in case of multiple processes."""
        return filelock.FileLock(str(self._cache_dir / "writelock"))

    def cached_date_range(self, date_from: datetime, date_to: datetime) -> bool:
        """Returns whether all assets in the given date range are cached."""
        date_range = self._guaranteed_date_range
        if date_range is None or date_from < date_range.from_date or date_to > date_range.to_date:
            return False
        return True

    def __contains__(self, asset_id):
        return asset_id in self._assets_cache

    def __getitem__(self, asset_id):
        return self._assets_cache[asset_id]

    def update(self, new_assets: List[_cache_asset], date_range: Optional[Tuple[datetime, datetime]]=None) -> None:
        """Update in memory cache."""
        size_before = len(self._assets_cache)
        self._assets_cache.update({asset.id: asset for asset in new_assets if asset is not None})
        size_after = len(self._assets_cache)
        if size_after != size_before:
            self._needs_cache_update = True

        if date_range is not None:
            d1, d2 = date_range
            if d1 is None or d2 is None or d1 > d2:
                raise ValueError("Invalid date range.")
            date_range_before = self._guaranteed_date_range
            if self._guaranteed_date_range is None:
                self._guaranteed_date_range = _date_range(d1, d2)
            else:
                if self._guaranteed_date_range.to_date < d1 or d2 < self._guaranteed_date_range.from_date:
                    # In this case the date ranges do not overlap so we can't make any guarantees about
                    # the assets in between. Instead we choose to just set it to the new date range.
                    self._guaranteed_date_range = _date_range(d1, d2)
                else:
                    self._guaranteed_date_range = _date_range(
                        _lowest_date(d1, self._guaranteed_date_range.from_date),
                        _highest_date(d2, self._guaranteed_date_range.to_date))

            if date_range_before != self._guaranteed_date_range:
                self._needs_cache_update = True

    def write_state(self) -> None:
        """Write current cache state to file. Does not provide locking if writing from many processes."""
        logger.info("Writing current cache state.")
        with self._assets_cache_path.open("wb") as f:
            cache_state = _cache_state(date_range=self._guaranteed_date_range, assets=self._assets_cache)
            pickle.dump(cache_state, f)
