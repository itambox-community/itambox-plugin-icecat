# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the Icecat Live JSON API client."""

import io
import json
import unittest
from urllib.error import HTTPError, URLError

from itambox_plugin_icecat.client import (
    IcecatAuthError,
    IcecatClient,
    IcecatError,
    IcecatNotFoundError,
    IcecatRateLimitError,
    parse_icecat_payload,
)

SAMPLE_PAYLOAD = {
    "data": {
        "GeneralInfo": {
            "IcecatId": 107654321,
            "Brand": "Lenovo",
            "ProductName": "ThinkPad T14 Gen 4",
            "Title": "Lenovo ThinkPad T14 Gen 4 Intel Core i7",
            "BrandPartCode": "21HD002UGE",
            "GTIN": ["0196804999999"],
            "Category": {"Name": {"Value": "Notebooks"}},
            "SummaryDescription": {"ShortSummaryDescription": "Business 14-inch notebook"},
        },
        "Image": {
            "HighPic": "https://images.icecat.biz/img/gallery/107654321.jpg",
        },
        "FeaturesGroups": [
            {
                "FeatureGroup": {"Name": {"Value": "Memory"}},
                "Features": [
                    {
                        "Feature": {
                            "ID": 1,
                            "Name": {"Value": "Internal memory"},
                            "Measure": {"Signs": {"_": "GB"}},
                        },
                        "RawValue": "16",
                        "PresentationValue": "16 GB",
                    }
                ],
            }
        ],
    }
}


class _FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class _RecordingOpener:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append((request, timeout))
        if self.error is not None:
            raise self.error
        return self.response


class IcecatClientTests(unittest.TestCase):
    def test_lookup_by_ean_sends_expected_query_and_token_header(self):
        opener = _RecordingOpener(response=_FakeResponse(json.dumps(SAMPLE_PAYLOAD).encode("utf-8")))
        client = IcecatClient(
            "demo-user",
            app_key="secret-app-key-value",
            language="de",
            timeout_seconds=7,
            opener=opener,
        )

        product = client.lookup_by_ean("0196804999999")

        self.assertEqual(product.icecat_id, "107654321")
        self.assertEqual(product.brand, "Lenovo")
        self.assertEqual(product.model, "ThinkPad T14 Gen 4")
        self.assertEqual(product.part_number, "21HD002UGE")
        self.assertEqual(product.ean, "0196804999999")
        self.assertEqual(len(product.features), 1)

        req, timeout = opener.requests[0]
        self.assertEqual(timeout, 7)
        self.assertIn("shopname=demo-user", req.full_url)
        self.assertIn("GTIN=0196804999999", req.full_url)
        self.assertIn("lang=de", req.full_url)
        self.assertEqual(req.get_header("Api-token"), "secret-app-key-value")

    def test_lookup_by_mpn_and_id_set_matched_by(self):
        opener = _RecordingOpener(response=_FakeResponse(json.dumps(SAMPLE_PAYLOAD).encode("utf-8")))
        client = IcecatClient("demo-user", opener=opener)

        mpn_product = client.lookup_by_mpn("Lenovo", "21HD002UGE")
        self.assertEqual(mpn_product.matched_by, "mpn")
        self.assertEqual(mpn_product.matched_value, "Lenovo / 21HD002UGE")

        id_product = client.lookup_by_id("107654321")
        self.assertEqual(id_product.matched_by, "icecat_id")
        self.assertEqual(id_product.matched_value, "107654321")

    def test_http_error_mapping_and_secret_redaction(self):
        cases = [
            (404, IcecatNotFoundError),
            (401, IcecatAuthError),
            (403, IcecatAuthError),
            (429, IcecatRateLimitError),
            (500, IcecatError),
        ]
        for status, expected in cases:
            with self.subTest(status=status):
                err = HTTPError(
                    "https://live.icecat.biz/api",
                    status,
                    "err",
                    hdrs=None,
                    fp=io.BytesIO(b""),
                )
                client = IcecatClient(
                    "demo-user",
                    app_key="super-secret-key",
                    opener=_RecordingOpener(error=err),
                )
                with self.assertRaises(expected) as caught:
                    client.lookup_by_ean("0196804999999")
                self.assertNotIn("super-secret-key", str(caught.exception))

    def test_network_error_raises_icecat_error(self):
        client = IcecatClient(
            "demo-user",
            opener=_RecordingOpener(error=URLError("connection refused")),
        )
        with self.assertRaises(IcecatError):
            client.lookup_by_ean("0196804999999")

    def test_parse_missing_data_raises_not_found(self):
        with self.assertRaises(IcecatNotFoundError):
            parse_icecat_payload(
                {"data": {}},
                language="en",
                matched_by="ean",
                matched_value="0196804999999",
            )
