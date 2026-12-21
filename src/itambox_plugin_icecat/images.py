# SPDX-License-Identifier: Apache-2.0
"""SSRF-hardened product image downloader for Icecat assets."""

from __future__ import annotations

from pathlib import PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.core.files.base import ContentFile

ALLOWED_IMAGE_HOSTS = frozenset({"images.icecat.biz", "cdn.icecat.biz"})
ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MiB
USER_AGENT = "itambox-plugin-icecat/0.1"


class ImageDownloadError(Exception):
    """Raised when an Icecat product image cannot be safely downloaded."""


class _RefuseRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ImageDownloadError("Redirects are not permitted when downloading product images.")


def validate_image_url(url: str) -> str:
    """Ensure ``url`` is an HTTPS URL pointing at an allowlisted Icecat image host."""
    cleaned = (url or "").strip()
    parsed = urlparse(cleaned)
    if parsed.scheme != "https":
        raise ImageDownloadError("Image URL must use HTTPS.")
    hostname = (parsed.hostname or "").lower()
    if hostname not in ALLOWED_IMAGE_HOSTS:
        raise ImageDownloadError(f"Image host '{hostname}' is not in the Icecat allowlist.")
    if parsed.username or parsed.password:
        raise ImageDownloadError("Image URL must not include embedded credentials.")
    return cleaned


def download_icecat_image(
    url: str,
    *,
    icecat_id: str,
    timeout_seconds: int = 10,
    opener=None,
) -> tuple[str, ContentFile]:
    """Download an Icecat image safely and return ``(filename, ContentFile)``."""
    safe_url = validate_image_url(url)
    http_opener = opener or build_opener(_RefuseRedirectHandler())
    request = Request(safe_url, headers={"User-Agent": USER_AGENT}, method="GET")

    try:
        with http_opener.open(request, timeout=max(1, int(timeout_seconds))) as response:
            raw_type = (response.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            extension = ALLOWED_CONTENT_TYPES.get(raw_type)
            if not extension:
                raise ImageDownloadError(f"Unsupported image content type '{raw_type}'.")

            chunks: list[bytes] = []
            total = 0
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_IMAGE_BYTES:
                    raise ImageDownloadError("Image exceeds the 5 MiB size limit.")
                chunks.append(chunk)
    except ImageDownloadError:
        raise
    except (HTTPError, URLError, TimeoutError, OSError):
        raise ImageDownloadError("Failed to download image from Icecat.") from None

    data = b"".join(chunks)
    if not data:
        raise ImageDownloadError("Downloaded image is empty.")

    safe_stem = PurePosixPath(f"icecat_{icecat_id}").name
    filename = f"{safe_stem}{extension}"
    return filename, ContentFile(data, name=filename)
