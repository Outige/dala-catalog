"""Persistent image cache and build packaging shared by scraper and builders."""
from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "cache" / "product-images"
BUILD_PATH = Path("assets/images/products")
SITE_BUILD_PATH = Path("assets/images/site")
IMAGE_MODES = ("primary-local", "remote-only", "all-local")
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def check_cache():
    if CACHE.is_symlink():
        raise ValueError("Refusing to use a symlinked product image cache")


def main_url(product):
    gallery = product.get("gallery") or []
    return gallery[0].get("remote_url") if gallery and isinstance(gallery[0], dict) else None


def filename(url):
    parsed = urlsplit(url)
    suffix = Path(parsed.path).suffix.lower()
    if suffix not in EXTENSIONS:
        suffix = ".jpg"
    return hashlib.sha256(url.encode("utf-8")).hexdigest() + suffix


def cached_path(url):
    return CACHE / filename(url)


def download_images(assets, session, *, timeout=25, retries=3, delay=0.25, insecure=False):
    """Download every uncached image referenced by structured scraped assets."""
    check_cache()
    CACHE.mkdir(parents=True, exist_ok=True)
    result = {"downloaded": 0, "skipped_cached": 0, "missing_url": [], "failed": []}
    last_request = 0.0
    for asset in assets:
        url = asset.get("remote_url")
        asset_id = asset.get("id")
        if not url:
            result["missing_url"].append(asset_id)
            continue
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.hostname not in {"dala.co.za", "www.dala.co.za"}:
            result["failed"].append({"id": asset_id, "url": url, "error": "unexpected image host or scheme"})
            continue
        target = cached_path(url)
        if target.is_symlink():
            result["failed"].append({"id": asset_id, "url": url, "error": "symlinked cache file"})
            continue
        if target.is_file() and target.stat().st_size:
            result["skipped_cached"] += 1
            continue
        error = None
        for attempt in range(max(1, retries)):
            wait = delay - (time.monotonic() - last_request)
            if wait > 0:
                time.sleep(wait)
            temp_name = None
            try:
                with session.get(url, stream=True, timeout=timeout, verify=not insecure) as response:
                    last_request = time.monotonic()
                    response.raise_for_status()
                    if not response.headers.get("content-type", "").lower().startswith("image/"):
                        raise ValueError("response is not an image")
                    with tempfile.NamedTemporaryFile(dir=CACHE, prefix=".image-", delete=False) as temp:
                        temp_name = Path(temp.name)
                        for chunk in response.iter_content(chunk_size=65536):
                            if chunk:
                                temp.write(chunk)
                        if temp.tell() == 0:
                            raise ValueError("empty image response")
                os.replace(temp_name, target)
                result["downloaded"] += 1
                error = None
                break
            except Exception as exc:
                error = str(exc)
                if temp_name and temp_name.exists():
                    temp_name.unlink()
                if attempt + 1 < max(1, retries):
                    time.sleep(min(2 ** attempt, 8))
        if error:
            result["failed"].append({"id": asset_id, "url": url, "error": error})
    return result


def download_main_images(products, session, **kwargs):
    """Compatibility wrapper for callers selecting only primary product images."""
    assets = [{"id": product.get("id"), "remote_url": main_url(product)} for product in products]
    return download_images(assets, session, **kwargs)


def copy_cached_images(products, output, mode="primary-local", assets=None):
    """Copy selected cached images into one self-contained build directory."""
    if mode not in IMAGE_MODES:
        raise ValueError(f"Unknown image mode: {mode}")
    check_cache()
    copied = {}
    missing = []
    if mode == "remote-only":
        return copied, missing
    main_urls = {url for product in products if (url := main_url(product))}
    gallery_urls = {image.get("remote_url") for product in products for image in product.get("gallery", []) if isinstance(image, dict) and image.get("remote_url")}
    selected = [{"id": product.get("id"), "remote_url": main_url(product)} for product in products]
    if mode == "all-local":
        selected = [{"remote_url": url} for url in sorted({item.get("remote_url") for item in (assets or []) if item.get("remote_url")} | gallery_urls)]
    for asset in selected:
        url = asset.get("remote_url")
        if not url:
            missing.append({"product_id": asset.get("id"), "url": None})
            continue
        source = cached_path(url)
        if source.is_symlink():
            missing.append({"product_id": asset.get("id"), "url": url})
            continue
        if not source.is_file() or source.stat().st_size == 0:
            missing.append({"product_id": asset.get("id"), "url": url})
            continue
        if url not in copied:
            relative = BUILD_PATH if url in gallery_urls or url in main_urls else SITE_BUILD_PATH
            destination = output / relative
            destination.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination / source.name)
            copied[url] = (relative / source.name).as_posix()
    return copied, missing
