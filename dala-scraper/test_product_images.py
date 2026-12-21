"""Focused tests for the persistent main-image cache."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import product_images


class FakeResponse:
    headers = {"content-type": "image/jpeg"}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield b"example image bytes"


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(url)
        return FakeResponse()


class ProductImageTests(unittest.TestCase):
    def test_cache_skips_existing_and_copies_to_independent_builds(self):
        url = "https://www.dala.co.za/files/example.jpg"
        products = [
            {"id": "one", "gallery": [{"remote_url": url}, {"remote_url": "https://www.dala.co.za/files/extra.jpg"}]},
            {"id": "two", "gallery": [{"remote_url": url}]},
            {"id": "three", "gallery": [{"remote_url": "https://www.dala.co.za/files/missing.jpg"}]},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            cache = Path(temporary) / "persistent"
            with patch.object(product_images, "CACHE", cache):
                session = FakeSession()
                result = product_images.download_main_images(products[:2], session, delay=0)
                self.assertEqual(result["downloaded"], 1)
                self.assertEqual(result["skipped_cached"], 1)
                self.assertEqual(session.calls, [url])
                product_images.download_main_images(products[:1], session, delay=0)
                self.assertEqual(session.calls, [url])
                self.assertNotEqual(product_images.filename(url), product_images.filename(products[2]["gallery"][0]["remote_url"]))
                first, missing_first = product_images.copy_cached_images(products, Path(temporary) / "first")
                second, missing_second = product_images.copy_cached_images(products, Path(temporary) / "second")
                self.assertEqual(len(first), 1)
                self.assertEqual([x["product_id"] for x in missing_first], ["three"])
                self.assertEqual(missing_first, missing_second)
                self.assertEqual((Path(temporary) / "first" / first[url]).read_bytes(), b"example image bytes")
                self.assertEqual((Path(temporary) / "second" / second[url]).read_bytes(), b"example image bytes")
                remote, remote_missing = product_images.copy_cached_images(products, Path(temporary) / "remote", "remote-only")
                self.assertEqual((remote, remote_missing), ({}, []))
                self.assertFalse((Path(temporary) / "remote").exists())
                extra = products[0]["gallery"][1]["remote_url"]
                site = "https://www.dala.co.za/files/category.jpg"
                product_images.download_images([{"remote_url": extra}, {"remote_url": site}], session, delay=0)
                all_images, all_missing = product_images.copy_cached_images(
                    products[:2], Path(temporary) / "all", "all-local",
                    assets=[{"remote_url": url}, {"remote_url": extra}, {"remote_url": site}])
                self.assertEqual(all_missing, [])
                self.assertEqual(set(all_images), {url, extra, site})
                self.assertTrue(all_images[extra].startswith("assets/images/products/"))
                self.assertTrue(all_images[site].startswith("assets/images/site/"))


if __name__ == "__main__":
    unittest.main()
