"""Scrape Dala public pages or reprocess previously cached HTML."""
import argparse
import json
from scraper.core import Crawler
from product_images import download_images
from scraper.core import ROOT, read_json, write_json

parser = argparse.ArgumentParser()
parser.add_argument("--reprocess-cache", action="store_true", help="Extract JSON without network access")
parser.add_argument("--cache-images", action="store_true", help="Download all missing images from existing assets.json without crawling")
parser.add_argument("--refresh", help="Fetch one URL again and discover its links")
parser.add_argument("--limit", type=int, default=0, help="Stop after this many newly visited URLs; resume later")
parser.add_argument("--delay", type=float, default=0.25, help="Minimum seconds between requests")
parser.add_argument("--timeout", type=float, default=25)
parser.add_argument("--retries", type=int, default=3)
parser.add_argument("--insecure", action="store_true", help="Allow the live site's currently invalid TLS certificate")
args = parser.parse_args()
if args.cache_images and (args.reprocess_cache or args.refresh or args.limit):
    parser.error("--cache-images cannot be combined with crawl or cache-reprocessing options")
crawler = Crawler(delay=args.delay, timeout=args.timeout, retries=args.retries, insecure=args.insecure, limit=args.limit)
if args.cache_images:
    assets = read_json(ROOT / "data" / "assets.json", [])
    if not assets:
        parser.error("data/assets.json is empty; scrape assets before caching images")
    result = {"image_cache": download_images(assets, crawler.session, timeout=args.timeout, retries=args.retries, delay=args.delay, insecure=args.insecure)}
    write_json(ROOT / "reports" / "image-cache.json", result)
else:
    result = crawler.run(args.reprocess_cache, args.refresh)
if args.cache_images:
    summary = {key: len(value) if isinstance(value, list) else value for key, value in result["image_cache"].items()}
    print(json.dumps({"image_cache": summary, "report": "reports/image-cache.json"}, indent=2))
else:
    print(json.dumps(result, indent=2))
