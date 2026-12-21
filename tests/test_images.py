# SPDX-License-Identifier: Apache-2.0
"""SSRF and validation tests for the Icecat product image downloader."""

import unittest

from itambox_plugin_icecat.images import (
    MAX_IMAGE_BYTES,
    ImageDownloadError,
    download_icecat_image,
    validate_image_url,
)


class _FakeImageResponse:
    def __init__(self, body: bytes, content_type: str = "image/png"):
        self._body = body
        self._offset = 0
        self.headers = {"Content-Type": content_type}

    def read(self, size=-1):
        if size < 0:
            chunk = self._body[self._offset :]
            self._offset = len(self._body)
            return chunk
        chunk = self._body[self._offset : self._offset + size]
        self._offset += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class _FakeOpener:
    def __init__(self, response):
        self._response = response

    def open(self, request, timeout=None):
        return self._response


class IcecatImageDownloadTests(unittest.TestCase):
    def test_validate_image_url_enforces_https_and_allowlist(self):
        self.assertEqual(
            validate_image_url("https://images.icecat.biz/img/gallery/123.jpg"),
            "https://images.icecat.biz/img/gallery/123.jpg",
        )
        for bad_url in (
            "http://images.icecat.biz/img/gallery/123.jpg",
            "https://127.0.0.1/img.jpg",
            "https://169.254.169.254/latest/meta-data/",
            "https://evil.example/img.jpg",
            "https://user:pass@images.icecat.biz/img.jpg",
            "",
        ):
            with self.subTest(url=bad_url):
                with self.assertRaises(ImageDownloadError):
                    validate_image_url(bad_url)

    def test_download_accepts_valid_png(self):
        png_bytes = b"\x89PNG\r\n\x1a\nfake-png-body"
        filename, content = download_icecat_image(
            "https://images.icecat.biz/img/gallery/42.png",
            icecat_id="42",
            opener=_FakeOpener(_FakeImageResponse(png_bytes, "image/png")),
        )
        self.assertEqual(filename, "icecat_42.png")
        self.assertEqual(content.read(), png_bytes)

    def test_download_rejects_bad_mime_and_oversized_payload(self):
        with self.assertRaises(ImageDownloadError):
            download_icecat_image(
                "https://images.icecat.biz/img/gallery/42.svg",
                icecat_id="42",
                opener=_FakeOpener(_FakeImageResponse(b"<svg/>", "image/svg+xml")),
            )

        with self.assertRaises(ImageDownloadError):
            download_icecat_image(
                "https://images.icecat.biz/img/gallery/big.jpg",
                icecat_id="42",
                opener=_FakeOpener(_FakeImageResponse(b"x" * (MAX_IMAGE_BYTES + 1), "image/jpeg")),
            )
