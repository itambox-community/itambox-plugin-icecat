# SPDX-License-Identifier: Apache-2.0
"""Fault-tolerant mapper from Icecat product data to ITAMbox core specifications."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from itambox_plugin_icecat.client import IcecatFeature, IcecatProduct

_NUMBER_RE = re.compile(r"(-?\d+(?:[.,]\d+)?)")
_RESOLUTION_RE = re.compile(r"([1-9]\d{1,4})\s*[xX×]\s*([1-9]\d{1,4})")
_IP_RATING_RE = re.compile(r"\b(IP[0-6X][0-9X]K?)\b", re.IGNORECASE)

# Map normalized Icecat category names to ITAMbox default category slugs.
CATEGORY_HINTS: dict[str, str] = {
    "notebooks": "laptops",
    "laptops": "laptops",
    "mobile workstations": "laptops",
    "pcs/workstations": "desktops",
    "desktops": "desktops",
    "mini pcs": "desktops",
    "all-in-one pcs/workstations": "desktops",
    "monitors": "monitors",
    "computer monitors": "monitors",
    "smartphones": "mobile-phones",
    "mobile phones": "mobile-phones",
    "tablets": "tablets",
    "servers": "servers",
    "network switches": "switches",
    "switches": "switches",
    "routers": "routers",
    "wireless routers": "routers",
    "wireless access points": "access-points",
    "access points": "access-points",
    "hardware firewalls": "firewalls",
    "firewalls": "firewalls",
    "printers": "printers",
    "multifunctionals": "printers",
    "laser/led printers": "printers",
    "inkjet printers": "printers",
    "uninterruptible power supplies (ups)": "ups",
    "ups": "ups",
}

_FORM_FACTOR_MAP: dict[str, str] = {
    "clamshell": "notebook",
    "convertible": "notebook",
    "notebook": "notebook",
    "laptop": "notebook",
    "desktop": "desktop",
    "mini pc": "desktop",
    "sff": "desktop",
    "all-in-one": "desktop",
    "tower": "tower",
    "midi tower": "tower",
    "rack": "rack",
    "rack-mounted": "rack",
    "blade": "blade",
    "tablet": "tablet",
    "slate": "tablet",
    "bar": "phone",
    "smartphone": "phone",
    "appliance": "appliance",
}

_MEMORY_TYPE_TOKENS: tuple[tuple[str, str], ...] = (
    ("lpddr5x", "lpddr5x"),
    ("lpddr5", "lpddr5"),
    ("lpddr4x", "lpddr4x"),
    ("ddr5", "ddr5"),
    ("ddr4", "ddr4"),
    ("ddr3", "ddr3"),
    ("hbm3", "hbm3"),
    ("hbm2", "hbm2"),
)

_OS_FAMILY_TOKENS: tuple[tuple[str, str], ...] = (
    ("windows server", "windows_server"),
    ("windows", "windows"),
    ("macos", "macos"),
    ("mac os", "macos"),
    ("chromeos", "chromeos"),
    ("chrome os", "chromeos"),
    ("ipados", "ipados"),
    ("ios", "ios"),
    ("android", "android"),
    ("linux", "linux"),
    ("ubuntu", "linux"),
    ("freebsd", "bsd"),
)

_WIFI_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?:\b802\.11be\b|\bwi-fi\s*7\b)", re.IGNORECASE), "802_11be"),
    (re.compile(r"(?:\b802\.11ax\b|\bwi-fi\s*6e?\b)", re.IGNORECASE), "802_11ax"),
    (re.compile(r"(?:\b802\.11ac\b|\bwi-fi\s*5\b)", re.IGNORECASE), "802_11ac"),
    (re.compile(r"\b802\.11n\b", re.IGNORECASE), "802_11n"),
    (re.compile(r"\b802\.11g\b", re.IGNORECASE), "802_11g"),
    (re.compile(r"\b802\.11b\b", re.IGNORECASE), "802_11b"),
    (re.compile(r"\b802\.11a\b", re.IGNORECASE), "802_11a"),
)

_STORAGE_MEDIUM_TOKENS: tuple[tuple[str, str], ...] = (
    ("ssd", "ssd"),
    ("hdd", "hdd"),
    ("flash", "flash"),
    ("emmc", "flash"),
    ("hybrid", "hybrid"),
    ("optical", "optical"),
    ("tape", "tape"),
)

_STORAGE_INTERFACE_TOKENS: tuple[tuple[str, str], ...] = (
    ("nvme", "nvme"),
    ("sata", "sata"),
    ("sas", "sas"),
    ("emmc", "emmc"),
    ("ufs", "ufs"),
    ("usb", "usb"),
)

_PRINT_TECH_TOKENS: tuple[tuple[str, str], ...] = (
    ("laser", "laser"),
    ("inkjet", "inkjet"),
    ("thermal", "thermal"),
    ("dot matrix", "dot_matrix"),
    ("dye-sublimation", "dye_sublimation"),
    ("solid ink", "solid_ink"),
)


@dataclass(frozen=True)
class MappedProduct:
    """Normalized ITAMbox fields and core specification values derived from Icecat."""

    icecat_id: str
    manufacturer: str
    model: str
    part_number: str
    ean: str
    description: str
    suggested_category_slug: str
    image_url: str
    language: str
    matched_by: str
    matched_value: str
    specs: dict[str, Any] = field(default_factory=dict)
    skipped_features: tuple[str, ...] = field(default_factory=tuple)
    payload_checksum: str = ""


def _parse_decimal(text: str) -> Decimal | None:
    match = _NUMBER_RE.search(text)
    if not match:
        return None
    raw = match.group(1).replace(",", ".")
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def _format_decimal(value: Decimal, scale: int) -> str:
    quant = Decimal("1") if scale == 0 else Decimal("1." + "0" * scale)
    rounded = value.quantize(quant, rounding=ROUND_HALF_UP)
    text = format(rounded, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _parse_bool(text: str) -> bool | None:
    lowered = text.strip().lower()
    if lowered in {"y", "yes", "true", "1", "ja"}:
        return True
    if lowered in {"n", "no", "false", "0", "nein"}:
        return False
    return None


def _convert_to_gib(text: str, unit: str) -> str | None:
    amount = _parse_decimal(text)
    if amount is None or amount < 0:
        return None
    combined = f"{text} {unit}".lower()
    if "tb" in combined or "tib" in combined:
        amount *= Decimal("1024")
    elif "mb" in combined or "mib" in combined:
        amount /= Decimal("1024")
    elif "gb" not in combined and "gib" not in combined:
        return None
    return _format_decimal(amount, 3)


def _convert_to_kg(text: str, unit: str) -> str | None:
    amount = _parse_decimal(text)
    if amount is None or amount < 0:
        return None
    combined = f"{text} {unit}".lower()
    if "kg" in combined:
        kg = amount
    elif re.search(r"\b(lb|lbs)\b", combined):
        kg = amount * Decimal("0.453592")
    elif re.search(r"\bg\b", combined) or unit.lower() == "g":
        kg = amount / Decimal("1000")
    else:
        return None
    return _format_decimal(kg, 3)


def _convert_to_inches(text: str, unit: str) -> str | None:
    amount = _parse_decimal(text)
    if amount is None or amount <= 0:
        return None
    combined = f"{text} {unit}".lower()
    if "cm" in combined:
        inches = amount / Decimal("2.54")
    elif "mm" in combined:
        inches = amount / Decimal("25.4")
    elif '"' in combined or "in" in combined or "zoll" in combined:
        inches = amount
    else:
        return None
    return _format_decimal(inches, 2)


def _convert_to_wh(text: str, unit: str) -> str | None:
    amount = _parse_decimal(text)
    if amount is None or amount < 0:
        return None
    combined = f"{text} {unit}".lower()
    if "kwh" in combined:
        wh = amount * Decimal("1000")
    elif "mwh" in combined:
        wh = amount / Decimal("1000")
    elif "wh" in combined:
        wh = amount
    else:
        return None
    return _format_decimal(wh, 3)


def _convert_to_watts(text: str, unit: str) -> str | None:
    amount = _parse_decimal(text)
    if amount is None or amount < 0:
        return None
    combined = f"{text} {unit}".lower()
    if "kw" in combined:
        watts = amount * Decimal("1000")
    elif "w" in combined:
        watts = amount
    else:
        return None
    return _format_decimal(watts, 3)


def _match_token(text: str, tokens: tuple[tuple[str, str], ...]) -> str | None:
    lowered = text.lower()
    for needle, key in tokens:
        if needle in lowered:
            return key
    return None


def _map_feature(feature: IcecatFeature) -> tuple[str, Any] | None:
    name = feature.name.lower()
    val = feature.presentation_value or feature.raw_value
    raw = feature.raw_value or val
    unit = feature.unit

    if name in {"processor model", "prozessor"}:
        return ("processor_model", val[:255])

    if name in {"processor cores", "anzahl prozessorkerne"}:
        parsed = _parse_decimal(raw)
        if parsed is not None and parsed >= 0:
            return ("core_count", int(parsed))
        return None

    if name in {"internal memory", "ram-speicher"}:
        gib = _convert_to_gib(val, unit)
        return ("memory_capacity", gib) if gib is not None else None

    if name in {"internal memory type", "interner speichertyp"}:
        choice = _match_token(val, _MEMORY_TYPE_TOKENS)
        return ("memory_type", choice) if choice else None

    if name in {"total storage capacity", "gesamtspeicherkapazität"}:
        gib = _convert_to_gib(val, unit)
        return ("storage_capacity", gib) if gib is not None else None

    if name in {"storage media", "speichermedien"}:
        choice = _match_token(val, _STORAGE_MEDIUM_TOKENS)
        return ("storage_medium", choice) if choice else None

    if name in {"ssd interface", "ssd-schnittstelle"}:
        choice = _match_token(val, _STORAGE_INTERFACE_TOKENS)
        return ("storage_interface", choice) if choice else None

    if name in {"display diagonal", "bildschirmdiagonale"}:
        inches = _convert_to_inches(val, unit)
        return ("display_size", inches) if inches is not None else None

    if name in {"display resolution", "bildschirmauflösung"}:
        match = _RESOLUTION_RE.search(val)
        if match:
            return ("display_resolution", f"{match.group(1)}x{match.group(2)}")
        return None

    if name in {"touchscreen"}:
        flag = _parse_bool(raw)
        return ("touch_supported", flag) if flag is not None else None

    if name in {"weight", "gewicht"}:
        kg = _convert_to_kg(val, unit)
        return ("weight", kg) if kg is not None else None

    if name in {"battery capacity", "batteriekapazität"}:
        wh = _convert_to_wh(val, unit)
        return ("battery_capacity", wh) if wh is not None else None

    if name in {"power consumption (max)", "power consumption (typical)", "stromverbrauch (max.)"}:
        watts = _convert_to_watts(val, unit)
        return ("power_consumption_max", watts) if watts is not None else None

    if name in {"ethernet lan (rj-45) ports", "anzahl ethernet-lan-anschlüsse (rj-45)"}:
        parsed = _parse_decimal(raw)
        if parsed is not None and parsed >= 0:
            return ("ethernet_port_count", int(parsed))
        return None

    if name in {"wi-fi standards", "wlan-standards"}:
        found = sorted({key for pattern, key in _WIFI_PATTERNS if pattern.search(val)})
        return ("wifi_standards", found) if found else None

    if name in {"operating system installed", "installiertes betriebssystem"}:
        choice = _match_token(val, _OS_FAMILY_TOKENS)
        return ("operating_system_family", choice) if choice else None

    if name in {"form factor", "formfaktor"}:
        lowered = val.lower()
        for needle, choice in _FORM_FACTOR_MAP.items():
            if needle in lowered:
                return ("form_factor", choice)
        return None

    if name in {"print technology", "drucktechnologie"}:
        choice = _match_token(val, _PRINT_TECH_TOKENS)
        return ("print_technology", choice) if choice else None

    if name in {"colour", "color", "farbe"} and "print" in feature.group.lower():
        flag = _parse_bool(raw)
        return ("color_supported", flag) if flag is not None else None

    if name in {"duplex printing", "doppelseitiger druck"}:
        flag = _parse_bool(raw)
        return ("duplex_supported", flag) if flag is not None else None

    if name in {"rohs compliance", "rohs-konform"}:
        flag = _parse_bool(raw)
        return ("rohs_compliant", flag) if flag is not None else None

    if name in {"international protection (ip) code", "schutzart (ip-code)"}:
        match = _IP_RATING_RE.search(val)
        return ("ip_rating", match.group(1).upper()) if match else None

    return None


def compute_checksum(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def map_icecat_product(product: IcecatProduct) -> MappedProduct:
    """Map an ``IcecatProduct`` to ITAMbox AssetType fields and core specs."""
    specs: dict[str, Any] = {}
    skipped: list[str] = []

    for feature in product.features:
        mapped = _map_feature(feature)
        if mapped is None:
            skipped.append(feature.name)
            continue
        key, value = mapped
        if key not in specs:
            specs[key] = value

    category_slug = CATEGORY_HINTS.get(product.category_name.strip().lower(), "")
    checksum_source = {
        "icecat_id": product.icecat_id,
        "manufacturer": product.brand,
        "model": product.model,
        "part_number": product.part_number,
        "ean": product.ean,
        "description": product.summary,
        "image_url": product.image_url,
        "specs": specs,
    }

    return MappedProduct(
        icecat_id=product.icecat_id,
        manufacturer=product.brand,
        model=product.model,
        part_number=product.part_number[:100],
        ean=product.ean[:14],
        description=product.summary,
        suggested_category_slug=category_slug,
        image_url=product.image_url,
        language=product.language,
        matched_by=product.matched_by,
        matched_value=product.matched_value,
        specs=specs,
        skipped_features=tuple(dict.fromkeys(skipped)),
        payload_checksum=compute_checksum(checksum_source),
    )
