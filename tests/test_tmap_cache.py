import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from tmap_cache import CacheMissError, CachedTmapClient  # noqa: E402


class FakeClient:
    def __init__(self):
        self.calls = 0

    def poi_search(self, **params):
        self.calls += 1
        return {"status": 0, "result": params}


class TmapCacheTests(unittest.TestCase):
    def test_network_is_disabled_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = CachedTmapClient(FakeClient(), Path(directory) / "cache.json")
            with self.assertRaises(CacheMissError):
                cache.poi_search(keyword="青岛市博物馆", boundary="region(青岛,0)")

    def test_explicit_network_fetch_is_cached(self):
        with tempfile.TemporaryDirectory() as directory:
            client = FakeClient()
            cache_path = Path(directory) / "cache.json"
            cache = CachedTmapClient(client, cache_path, allow_network=True, limits={"poi_search": 1})
            first = cache.poi_search(keyword="青岛市博物馆", boundary="region(青岛,0)")
            second = cache.poi_search(keyword="青岛市博物馆", boundary="region(青岛,0)")
            self.assertEqual(first, second)
            self.assertEqual(1, client.calls)
            self.assertTrue(cache_path.exists())


if __name__ == "__main__":
    unittest.main()
