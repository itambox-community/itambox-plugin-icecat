# SPDX-License-Identifier: Apache-2.0
"""HTTP client for the Icecat Live JSON API (Open Icecat and Full Icecat)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

ICECAT_API_URL = "https://live.icecat.biz/api"
USER_AGENT = "itambox-plugin-icecat/0.1"


class IcecatError(Exception):
    """Base error raised for Icecat API lookup failures."""


class IcecatNotFoundError(IcecatError):
    """Raised when Icecat has no product record for the given identifier."""


class IcecatAuthError(IcecatError):
    """Raised when Icecat rejects the configured credentials."""


class IcecatRateLimitError(IcecatError):
    """Raised when Icecat throttles requests (HTTP 429)."""


@dataclass(frozen=True)
class IcecatFeature:
    """Single normalized feature extracted from an Icecat datasheet."""

    feature_id: int | None
    name: str
    raw_value: str
    presentation_value: str
    unit: str = ""
    group: str = ""


@dataclass(frozen=True)
class IcecatProduct:
    """Structured representation of an Icecat product payload."""

    icecat_id: str
    brand: str
    model: str
    title: str
    part_number: str
    ean: str
    category_name: str
    summary: str
    image_url: str
    language: str
    matched_by: str
    matched_value: str
    features: tuple[IcecatFeature, ...] = field(default_factory=tuple)


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise IcecatError("Unexpected redirect from Icecat API.")


def _extract_localized_text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for key in ("Value", "value", "Name", "name", "ShortSummaryDescription", "LongSummaryDescription"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
    return ""


def _extract_ean(general: dict[str, Any], fallback: str = "") -> str:
    gtins = general.get("GTIN")
    if isinstance(gtins, list):
        for item in gtins:
            text = str(item).strip()
            if text.isdigit() and len(text) <= 14:
                return text
    elif isinstance(gtins, str) and gtins.strip().isdigit():
        return gtins.strip()[:14]
    return fallback.strip()[:14]


def _extract_features(data: dict[str, Any]) -> tuple[IcecatFeature, ...]:
    extracted: list[IcecatFeature] = []
    groups = data.get("FeaturesGroups")
    if not isinstance(groups, list):
        return ()
    for group in groups:
        if not isinstance(group, dict):
            continue
        group_name = _extract_localized_text(group.get("FeatureGroup", {}).get("Name"))
        features = group.get("Features")
        if not isinstance(features, list):
            continue
        for entry in features:
            if not isinstance(entry, dict):
                continue
            feature_meta = entry.get("Feature") if isinstance(entry.get("Feature"), dict) else {}
            raw_id = feature_meta.get("ID")
            try:
                feature_id = int(raw_id) if raw_id is not None else None
            except (TypeError, ValueError):
                feature_id = None
            name = _extract_localized_text(feature_meta.get("Name"))
            unit = _extract_localized_text(feature_meta.get("Measure", {}).get("Signs", {}).get("_"))
            raw_val = str(entry.get("RawValue") or entry.get("Value") or "").strip()
            pres_val = str(entry.get("PresentationValue") or raw_val).strip()
            if name and (raw_val or pres_val):
                extracted.append(
                    IcecatFeature(
                        feature_id=feature_id,
                        name=name,
                        raw_value=raw_val,
                        presentation_value=pres_val,
                        unit=unit,
                        group=group_name,
                    )
                )
    return tuple(extracted)


def parse_icecat_payload(
    payload: dict[str, Any],
    *,
    language: str,
    matched_by: str,
    matched_value: str,
) -> IcecatProduct:
    """Parse a raw Icecat Live JSON API response into an ``IcecatProduct``."""
    data = payload.get("data")
    if not isinstance(data, dict):
        raise IcecatNotFoundError("Icecat returned no product data.")
    general = data.get("GeneralInfo")
    if not isinstance(general, dict):
        raise IcecatNotFoundError("Icecat response is missing GeneralInfo.")

    icecat_id = str(general.get("IcecatId") or "").strip()
    if not icecat_id:
        raise IcecatNotFoundError("Icecat response is missing IcecatId.")

    brand = str(general.get("Brand") or "").strip()
    product_name = str(general.get("ProductName") or "").strip()
    title = str(general.get("Title") or "").strip()
    model = product_name or title
    part_number = str(general.get("BrandPartCode") or "").strip()
    ean = _extract_ean(general, fallback=matched_value if matched_by == "ean" else "")
    category_name = _extract_localized_text(general.get("Category", {}).get("Name"))

    summary_info = general.get("SummaryDescription")
    summary = ""
    if isinstance(summary_info, dict):
        summary = str(
            summary_info.get("ShortSummaryDescription") or summary_info.get("LongSummaryDescription") or ""
        ).strip()
    if not summary:
        description_info = general.get("Description")
        if isinstance(description_info, dict):
            summary = str(description_info.get("ShortDesc") or "").strip()

    image_info = data.get("Image")
    image_url = ""
    if isinstance(image_info, dict):
        for key in ("HighPic", "Pic500x500", "LowPic"):
            candidate = image_info.get(key)
            if isinstance(candidate, str) and candidate.strip():
                image_url = candidate.strip()
                break

    return IcecatProduct(
        icecat_id=icecat_id,
        brand=brand,
        model=model,
        title=title or f"{brand} {model}".strip(),
        part_number=part_number,
        ean=ean,
        category_name=category_name,
        summary=summary,
        image_url=image_url,
        language=language,
        matched_by=matched_by,
        matched_value=matched_value,
        features=_extract_features(data),
    )


class IcecatClient:
    """Thin client for the Icecat Live JSON API."""

    def __init__(
        self,
        username: str,
        *,
        app_key: str = "",
        language: str = "en",
        timeout_seconds: int = 10,
        opener=None,
    ) -> None:
        self.username = username.strip()
        self.app_key = (app_key or "").strip()
        self.language = (language or "en").strip().lower()
        self.timeout_seconds = max(1, int(timeout_seconds))
        self._opener = opener or build_opener(_NoRedirectHandler())

    def _fetch(self, params: dict[str, str], *, matched_by: str, matched_value: str) -> IcecatProduct:
        query = {
            "shopname": self.username,
            "lang": params.get("lang") or self.language,
            "content": "",
            **params,
        }
        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        if self.app_key:
            headers["api-token"] = self.app_key

        url = f"{ICECAT_API_URL}?{urlencode(query)}"
        request = Request(url, headers=headers, method="GET")
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                raw_bytes = response.read()
        except HTTPError as exc:
            if exc.code == 404:
                raise IcecatNotFoundError("Product was not found in Icecat.") from None
            if exc.code in (401, 403):
                raise IcecatAuthError(
                    "Icecat rejected the configured credentials or brand is unavailable in your Icecat tier."
                ) from None
            if exc.code == 429:
                raise IcecatRateLimitError("Icecat API rate limit exceeded; please retry shortly.") from None
            raise IcecatError(f"Icecat API returned HTTP {exc.code}.") from None
        except (URLError, TimeoutError, OSError):
            raise IcecatError("Could not reach the Icecat API.") from None

        try:
            payload = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise IcecatError("Icecat API returned an invalid JSON payload.") from None

        if not isinstance(payload, dict):
            raise IcecatError("Icecat API returned an unexpected payload.")

        return parse_icecat_payload(
            payload,
            language=query["lang"],
            matched_by=matched_by,
            matched_value=matched_value,
        )

    def lookup_by_ean(self, ean: str, *, language: str | None = None) -> IcecatProduct:
        cleaned = ean.strip()
        if not cleaned:
            raise IcecatError("EAN/GTIN must not be empty.")
        params = {"GTIN": cleaned}
        if language:
            params["lang"] = language.strip().lower()
        return self._fetch(params, matched_by="ean", matched_value=cleaned)

    def lookup_by_mpn(
        self,
        brand: str,
        part_number: str,
        *,
        language: str | None = None,
    ) -> IcecatProduct:
        cleaned_brand = brand.strip()
        cleaned_mpn = part_number.strip()
        if not cleaned_brand or not cleaned_mpn:
            raise IcecatError("Both brand and part number are required for MPN lookup.")
        params = {"Brand": cleaned_brand, "ProductCode": cleaned_mpn}
        if language:
            params["lang"] = language.strip().lower()
        return self._fetch(
            params,
            matched_by="mpn",
            matched_value=f"{cleaned_brand} / {cleaned_mpn}",
        )

    def lookup_by_id(self, icecat_id: str, *, language: str | None = None) -> IcecatProduct:
        cleaned = str(icecat_id).strip()
        if not cleaned:
            raise IcecatError("Icecat ID must not be empty.")
        params = {"icecat_id": cleaned}
        if language:
            params["lang"] = language.strip().lower()
        return self._fetch(params, matched_by="icecat_id", matched_value=cleaned)
