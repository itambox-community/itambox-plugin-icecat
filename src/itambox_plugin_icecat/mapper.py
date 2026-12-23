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

# Modular hardware sub-assemblies belong in ITAMbox's Component catalogue, not
# in the serialized Asset Type catalogue. Keys are normalized Icecat categories.
TARGET_ASSET_TYPE = "asset_type"
TARGET_COMPONENT = "component"

COMPONENT_CATEGORY_HINTS: dict[str, str] = {
    "graphics cards": "gpu",
    "graphics card": "gpu",
    "graphic cards": "gpu",
    "video cards": "gpu",
    "graphics adapters": "gpu",
    "memory modules": "ram-memory",
    "memory module": "ram-memory",
    "ram modules": "ram-memory",
    "internal memory modules": "ram-memory",
    "solid state drives": "ssd-nvme",
    "solid state drive": "ssd-nvme",
    "internal solid state drives": "ssd-nvme",
    "ssds": "ssd-nvme",
    "internal hard drives": "hdd",
    "hard drives": "hdd",
    "hard disk drives": "hdd",
    "internal hard disk drives": "hdd",
    "processors": "cpu",
    "processor": "cpu",
    "cpus": "cpu",
    "cpu": "cpu",
    "network cards": "nic",
    "network card": "nic",
    "network interface cards": "nic",
    "network adapters": "nic",
    "network interface adapters": "nic",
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
    "rack-mountable": "rack",
    "blade": "blade",
    "tablet": "tablet",
    "slate": "tablet",
    "bar": "phone",
    "smartphone": "phone",
    "appliance": "appliance",
    "expansion card": "module",
    "full-height": "module",
    "half-length": "module",
    "fh/hl": "module",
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
    target_kind: str = TARGET_ASSET_TYPE
    extra_specs: dict[str, Any] = field(default_factory=dict)

    @property
    def component_specs(self) -> dict[str, Any]:
        """Full JSON spec payload for an ITAMbox Component (core keys first)."""
        return {**self.specs, **self.extra_specs}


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


def _parse_int_value(text: str) -> int | None:
    value = _parse_decimal(text)
    if value is None or value < 0 or value != value.to_integral_value():
        return None
    return int(value)


def _parse_bounds(text: str, unit: str = "") -> tuple[Decimal, Decimal] | None:
    source = re.sub(r"(?<=\d)\s*[-–—]\s*(?=\d)", " ", f"{text or ''} {unit or ''}")
    values: list[Decimal] = []
    for match in _NUMBER_RE.findall(source):
        try:
            values.append(Decimal(match.replace(",", ".")))
        except InvalidOperation:
            continue
    if not values:
        return None
    if len(values) == 1:
        return values[0], values[0]
    return values[0], values[1]


def _parse_voltage_bounds(text: str, unit: str) -> tuple[str, str] | None:
    bounds = _parse_bounds(text, unit)
    if bounds is None:
        return None
    source = f"{text} {unit}".lower()
    factor = Decimal("1000") if "kv" in source else Decimal("0.001") if "mv" in source else Decimal("1")
    return (_format_decimal(bounds[0] * factor, 3), _format_decimal(bounds[1] * factor, 3))


def _parse_temperature_bounds(text: str, unit: str) -> tuple[str, str] | None:
    bounds = _parse_bounds(text, unit)
    if bounds is None:
        return None
    source = f"{text} {unit}".lower()
    low, high = bounds
    if "°f" in source or "fahrenheit" in source:
        low = (low - Decimal("32")) * Decimal("5") / Decimal("9")
        high = (high - Decimal("32")) * Decimal("5") / Decimal("9")
    elif "kelvin" in source or re.search(r"\bk\b", source):
        low -= Decimal("273.15")
        high -= Decimal("273.15")
    return (_format_decimal(low, 2), _format_decimal(high, 2))


def _convert_to_gbit(text: str, unit: str) -> str | None:
    amount = _parse_decimal(text)
    if amount is None or amount < 0:
        return None
    combined = f"{text} {unit}".lower()
    if "tbit" in combined:
        amount *= Decimal("1000")
    elif "gbit" in combined:
        pass
    elif "mbit" in combined:
        amount /= Decimal("1000")
    elif "kbit" in combined:
        amount /= Decimal("1000000")
    else:
        return None
    return _format_decimal(amount, 3)


def _convert_to_va(text: str, unit: str) -> str | None:
    amount = _parse_decimal(text)
    if amount is None or amount < 0:
        return None
    combined = f"{text} {unit}".lower()
    if "kva" in combined:
        amount *= Decimal("1000")
    elif "va" not in combined:
        return None
    return _format_decimal(amount, 3)


def _parse_duration_minutes(text: str, unit: str) -> int | None:
    amount = _parse_decimal(text)
    if amount is None or amount < 0:
        return None
    combined = f"{text} {unit}".lower()
    if "hour" in combined or re.search(r"\bh\b", combined):
        amount *= Decimal("60")
    elif "min" in combined:
        pass
    elif "second" in combined or re.search(r"\bs\b", combined):
        amount /= Decimal("60")
    else:
        return None
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _parse_decimal_field(text: str, *, scale: int) -> str | None:
    amount = _parse_decimal(text)
    if amount is None or amount < 0:
        return None
    return _format_decimal(amount, scale)


_ETHERNET_SPEED_ORDER: tuple[tuple[str, Decimal], ...] = (
    ("10m", Decimal("10")),
    ("100m", Decimal("100")),
    ("1g", Decimal("1000")),
    ("2_5g", Decimal("2500")),
    ("5g", Decimal("5000")),
    ("10g", Decimal("10000")),
    ("25g", Decimal("25000")),
    ("40g", Decimal("40000")),
    ("50g", Decimal("50000")),
    ("100g", Decimal("100000")),
    ("200g", Decimal("200000")),
    ("400g", Decimal("400000")),
)


def _parse_ethernet_speeds(text: str, unit: str) -> list[str] | None:
    source = f"{text} {unit}".lower()
    matched: set[str] = set()
    for match in re.finditer(
        r"((?:\d+(?:\.\d+)?\s*[,/]\s*)*\d+(?:\.\d+)?)\s*(kilo|mega|giga|k|m|g)?\s*(?:bit|bps|b/s)",
        source,
    ):
        numbers_text, prefix = match.groups()
        multiplier = {
            "kilo": Decimal("0.001"),
            "k": Decimal("0.001"),
            "mega": Decimal("1"),
            "m": Decimal("1"),
            "giga": Decimal("1000"),
            "g": Decimal("1000"),
            None: Decimal("1"),
        }[prefix]
        for number in re.findall(r"\d+(?:\.\d+)?", numbers_text):
            mbit = Decimal(number) * multiplier
            for key, value in _ETHERNET_SPEED_ORDER:
                if mbit == value:
                    matched.add(key)
    if not matched:
        if "gigabit ethernet" in source:
            matched.add("1g")
        elif "fast ethernet" in source:
            matched.add("100m")
    if not matched:
        return None
    return [key for key, _value in _ETHERNET_SPEED_ORDER if key in matched]


_MANAGEMENT_CHECKS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("https", (r"https",)),
    ("ssh", (r"\bssh\b",)),
    ("redfish", (r"\bredfish\b",)),
    ("ipmi", (r"\bipmi\b",)),
    ("wsman", (r"\bws-?man\b",)),
    ("rest", (r"\brest(?:ful)?\b",)),
    ("graphql", (r"\bgraphql\b",)),
)


def _parse_management_protocols(text: str) -> list[str] | None:
    lowered = text.lower()
    found = [key for key, patterns in _MANAGEMENT_CHECKS if any(re.search(p, lowered) for p in patterns)]
    if "snmp" in lowered:
        snmp = []
        if re.search(r"v1\b|\b1\b", lowered):
            snmp.append("snmpv1")
        if re.search(r"v2c?\b|\b2c?\b", lowered):
            snmp.append("snmpv2c")
        if re.search(r"v3\b|\b3\b", lowered):
            snmp.append("snmpv3")
        found.extend(snmp)
    order = ["https", "ssh", "snmpv1", "snmpv2c", "snmpv3", "redfish", "ipmi", "wsman", "rest", "graphql"]
    return [key for key in order if key in found] or None


def _tokens_in(text: str, token_map: tuple[tuple[str, str], ...]) -> list[str] | None:
    lowered = text.lower()
    found: list[str] = []
    for needle, key in token_map:
        if re.search(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])", lowered):
            if key not in found:
                found.append(key)
    return found or None


_SENSOR_TOKENS: tuple[tuple[str, str], ...] = (
    ("temperature", "temperature"),
    ("humidity", "humidity"),
    ("pressure", "pressure"),
    ("light", "light"),
    ("motion", "motion"),
    ("vibration", "vibration"),
    ("current", "current"),
    ("voltage", "voltage"),
    ("power", "power"),
    ("energy", "energy"),
    ("flow", "flow"),
    ("level", "level"),
    ("gas", "gas"),
    ("smoke", "smoke"),
    ("position", "position"),
)

_INDUSTRIAL_TOKENS: tuple[tuple[str, str], ...] = (
    ("modbus rtu", "modbus_rtu"),
    ("modbus tcp", "modbus_tcp"),
    ("profinet", "profinet"),
    ("profibus", "profibus"),
    ("ethernet/ip", "ethernet_ip"),
    ("ethernet/ip", "ethernet_ip"),
    ("ethercat", "ethercat"),
    ("bacnet/ip", "bacnet_ip"),
    ("opc ua", "opc_ua"),
    ("canopen", "canopen"),
)

_REGULATORY_TOKENS: tuple[tuple[str, str], ...] = (
    ("ce", "ce"),
    ("fcc", "fcc"),
    ("ul", "ul"),
    ("csa", "csa"),
    ("ukca", "ukca"),
    ("vcci", "vcci"),
    ("rcm", "rcm"),
    ("eac", "eac"),
)

_COUNTRY_ISO2: dict[str, str] = {
    "australia": "AU",
    "austria": "AT",
    "belgium": "BE",
    "brazil": "BR",
    "bulgaria": "BG",
    "canada": "CA",
    "china": "CN",
    "croatia": "HR",
    "czech republic": "CZ",
    "czechia": "CZ",
    "denmark": "DK",
    "finland": "FI",
    "france": "FR",
    "germany": "DE",
    "greece": "GR",
    "hungary": "HU",
    "india": "IN",
    "indonesia": "ID",
    "ireland": "IE",
    "israel": "IL",
    "italy": "IT",
    "japan": "JP",
    "malaysia": "MY",
    "mexico": "MX",
    "netherlands": "NL",
    "norway": "NO",
    "philippines": "PH",
    "poland": "PL",
    "portugal": "PT",
    "romania": "RO",
    "serbia": "RS",
    "singapore": "SG",
    "slovakia": "SK",
    "slovenia": "SI",
    "south korea": "KR",
    "korea": "KR",
    "spain": "ES",
    "sweden": "SE",
    "switzerland": "CH",
    "taiwan": "TW",
    "thailand": "TH",
    "turkey": "TR",
    "ukraine": "UA",
    "united kingdom": "GB",
    "united states": "US",
    "usa": "US",
    "vietnam": "VN",
}


def _parse_country_iso2(text: str) -> str | None:
    value = text.strip()
    if re.fullmatch(r"[A-Za-z]{2}", value):
        return value.upper()
    return _COUNTRY_ISO2.get(value.lower())


def _parse_energy_certifications(text: str) -> list[str] | None:
    lowered = text.lower()
    found: list[str] = []
    if "energy star" in lowered:
        found.append("energy_star")
    if "epeat" in lowered:
        for level in ("bronze", "silver", "gold"):
            if level in lowered:
                found.append(f"epeat_{level}")
    if "80 plus" in lowered or "80plus" in lowered:
        levels = [level for level in ("bronze", "silver", "gold", "platinum", "titanium") if level in lowered]
        if levels:
            found.extend(f"80plus_{level}" for level in levels)
        else:
            found.append("80plus")
    order = [
        "energy_star",
        "epeat_bronze",
        "epeat_silver",
        "epeat_gold",
        "80plus",
        "80plus_bronze",
        "80plus_silver",
        "80plus_gold",
        "80plus_platinum",
        "80plus_titanium",
    ]
    return [key for key in order if key in found] or None


def _network_functions_from_category(category_name: str) -> list[str] | None:
    lowered = (category_name or "").lower()
    if "switch" in lowered:
        return ["switch"]
    if "router" in lowered:
        return ["router"]
    if "firewall" in lowered:
        return ["firewall"]
    if "access point" in lowered:
        return ["wlan_ap"]
    if "wireless controller" in lowered:
        return ["wlan_controller"]
    if "load balanc" in lowered:
        return ["load_balancer"]
    if "modem" in lowered:
        return ["modem"]
    if "gateway" in lowered:
        return ["gateway"]
    if "bridge" in lowered:
        return ["bridge"]
    return None


def _feature_pairs(mapped):
    if mapped is None:
        return ()
    if isinstance(mapped, list):
        return tuple(mapped)
    return (mapped,)


def _map_feature(feature: IcecatFeature) -> tuple[str, Any] | list[tuple[str, Any]] | None:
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
        found = {key for pattern, key in _WIFI_PATTERNS if pattern.search(val)}
        order = ["802_11a", "802_11b", "802_11g", "802_11n", "802_11ac", "802_11ax", "802_11be"]
        return ("wifi_standards", [key for key in order if key in found]) if found else None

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

    if name in {"rack capacity", "rack units", "height in rack units"}:
        value = _parse_int_value(raw)
        if value is not None and 0 <= value <= 100:
            return ("rack_units", _format_decimal(Decimal(value), 1))
        return None

    if name in {
        "number of hdd bays",
        "number of drive bays",
        "drive bays",
        "drive bay count",
        "hdd bays",
    }:
        value = _parse_int_value(raw)
        return ("drive_bay_count", value) if value is not None and value <= 65535 else None

    if name in {"hot-swap", "hot swap", "hot-swappable", "hot swap supported", "hot-swap supported"}:
        flag = _parse_bool(raw)
        return ("hot_swap_supported", flag) if flag is not None else None

    if "usb" in name and (
        "ports quantity" in name or "ports count" in name or name in {"usb ports", "number of usb ports"}
    ):
        value = _parse_int_value(raw)
        return ("usb_port_count", value) if value is not None and value <= 1024 else None

    if "poe" in name and "budget" in name:
        watts = _convert_to_watts(val, unit)
        return ("poe_budget", watts) if watts is not None else None

    if "poe" in name and "port" in name:
        value = _parse_int_value(raw)
        return ("poe_port_count", value) if value is not None and value <= 65535 else None

    if name in {
        "ethernet ports quantity",
        "number of ethernet ports",
        "ethernet lan ports",
        "ethernet lan (rj-45) ports quantity",
    }:
        value = _parse_int_value(raw)
        return ("ethernet_port_count", value) if value is not None and value <= 65535 else None

    if name in {
        "ethernet lan data rates",
        "ethernet interface type",
        "supported ethernet speeds",
        "ethernet speed",
        "ethernet speeds",
    }:
        speeds = _parse_ethernet_speeds(val, unit)
        return ("ethernet_speeds", speeds) if speeds else None

    if name in {"switching capacity", "switching bandwidth", "backplane capacity"}:
        gbit = _convert_to_gbit(val, unit)
        return ("switching_capacity", gbit) if gbit is not None else None

    if name in {"ac input voltage", "input voltage", "ac input voltage range", "operating voltage"}:
        bounds = _parse_voltage_bounds(val, unit)
        if bounds is None:
            return None
        return [
            ("input_voltage_min", bounds[0]),
            ("input_voltage_max", bounds[1]),
        ]

    if name in {
        "thermal design power (tdp)",
        "thermal design power",
        "tdp",
        "maximum power consumption",
        "power consumption (max.)",
    }:
        watts = _convert_to_watts(val, unit)
        return ("power_consumption_max", watts) if watts is not None else None

    if name in {"output power", "rated output power", "ups output power", "power output"}:
        watts = _convert_to_watts(val, unit)
        return ("power_output", watts) if watts is not None else None

    if name in {"output apparent power", "apparent power", "rated apparent power"}:
        va = _convert_to_va(val, unit)
        return ("apparent_power", va) if va is not None else None

    if name in {"battery runtime", "battery life", "battery life (max)"}:
        minutes = _parse_duration_minutes(val, unit)
        return ("battery_runtime", minutes) if minutes is not None and minutes <= 5256000 else None

    if "battery runtime" in name and "load" in name:
        watts = _convert_to_watts(val, unit)
        return ("battery_runtime_load", watts) if watts is not None else None

    if name in {
        "rear camera resolution (numeric)",
        "main camera resolution",
        "camera resolution",
        "primary camera resolution",
    }:
        amount = _parse_decimal(val)
        if amount is not None and 0 <= amount <= 10000:
            return ("camera_resolution", _format_decimal(amount, 2))
        return None

    if name.startswith("print speed") and ("black" in name or "mono" in name or name == "print speed"):
        speed = _parse_decimal_field(val, scale=2)
        return ("print_speed", speed) if speed is not None else None

    if name in {"management protocols", "management protocol", "supported management protocols"}:
        protocols = _parse_management_protocols(val)
        return ("management_protocols", protocols) if protocols else None

    if name in {
        "operating temperature (t-t)",
        "operating temperature range",
        "operating temperature",
    }:
        bounds = _parse_temperature_bounds(val, unit)
        if bounds is None:
            return None
        return [
            ("operating_temperature_min", bounds[0]),
            ("operating_temperature_max", bounds[1]),
        ]

    if name in {"outdoor", "outdoor rated", "outdoor use", "weatherproof"}:
        flag = _parse_bool(raw)
        return ("outdoor_rated", flag) if flag is not None else None

    if name in {
        "noise level",
        "sound pressure level",
        "acoustic pressure emissions",
        "acoustic level",
        "sound emission",
    }:
        level_amount = _parse_decimal(val)
        if level_amount is not None and 0 <= level_amount <= 250:
            return ("acoustic_level", _format_decimal(level_amount, 2))
        return None

    if name in {"sensor type", "sensor types", "measurement parameters", "measured parameters", "detectable parameters"}:
        sensors = _tokens_in(val, _SENSOR_TOKENS)
        return ("sensor_types", sensors) if sensors else None

    if name in {"number of analog inputs", "analog inputs quantity", "analog input count", "analog inputs"}:
        value = _parse_int_value(raw)
        return ("analog_input_count", value) if value is not None and value <= 65535 else None

    if name in {"number of digital inputs", "digital inputs quantity", "digital input count", "digital inputs"}:
        value = _parse_int_value(raw)
        return ("digital_input_count", value) if value is not None and value <= 65535 else None

    if name in {"industrial protocols", "supported industrial protocols", "fieldbus protocols", "supported fieldbus protocols"}:
        protocols = _tokens_in(val, _INDUSTRIAL_TOKENS)
        return ("industrial_protocols", protocols) if protocols else None

    if name in {"certification", "certifications", "regulatory certifications", "regulatory approvals", "certificates"}:
        certifications = _tokens_in(val, _REGULATORY_TOKENS)
        return ("regulatory_certifications", certifications) if certifications else None

    if name in {"energy star", "energy star certified"}:
        flag = _parse_bool(raw)
        return ("energy_certifications", ["energy_star"]) if flag else None

    if name in {
        "energy certifications",
        "sustainability certificates",
        "80 plus certification",
        "epeat certification",
    }:
        certifications = _parse_energy_certifications(f"{feature.name} {val}")
        return ("energy_certifications", certifications) if certifications else None

    if name in {"rohs", "rohs compliant", "rohs compliance declared"}:
        flag = _parse_bool(raw)
        return ("rohs_compliant", flag) if flag is not None else None

    if name in {"country of origin", "origin country", "manufacturing country"}:
        code = _parse_country_iso2(val)
        return ("country_of_origin", code) if code else None

    if name in {"storage interface", "storage drive interface", "drive interface"}:
        choice = _match_token(val, _STORAGE_INTERFACE_TOKENS)
        return ("storage_interface", choice) if choice else None

    if name in {"operating system"}:
        choice = _match_token(val, _OS_FAMILY_TOKENS)
        return ("operating_system_family", choice) if choice else None

    return None


def compute_checksum(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _normalize_product_token(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _part_number_for_output(part_number: str, model: str) -> str:
    """Keep Icecat's BrandPartCode only when it is not merely the model name."""
    code = (part_number or "").strip()
    if not code:
        return ""
    if _normalize_product_token(code) == _normalize_product_token(model):
        return ""
    return code[:100]


def _component_spec_key(name: str, existing: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", (name or "").lower()).strip("_") or "feature"
    if base[0].isdigit():
        base = f"feature_{base}"
    base = base[:64].rstrip("_") or "feature"
    key = base
    suffix = 2
    while key in existing:
        tail = f"_{suffix}"
        key = f"{base[: 64 - len(tail)].rstrip('_')}{tail}"
        suffix += 1
    return key


def map_icecat_product(product: IcecatProduct) -> MappedProduct:
    """Map an ``IcecatProduct`` to ITAMbox fields and specification values."""
    specs: dict[str, Any] = {}
    extra_specs: dict[str, Any] = {}
    skipped: list[str] = []

    normalized_category = product.category_name.strip().lower()
    component_slug = COMPONENT_CATEGORY_HINTS.get(normalized_category)
    if component_slug:
        target_kind = TARGET_COMPONENT
        category_slug = component_slug
    else:
        target_kind = TARGET_ASSET_TYPE
        category_slug = CATEGORY_HINTS.get(normalized_category, "")

    for feature in product.features:
        mapped = _map_feature(feature)
        pairs = _feature_pairs(mapped)
        if not pairs:
            skipped.append(feature.name)
            extra_value = (feature.presentation_value or feature.raw_value or "").strip()
            if extra_value:
                key = _component_spec_key(feature.name, set(specs) | set(extra_specs))
                extra_specs[key] = extra_value
            continue
        for key, value in pairs:
            if key == "usb_port_count" and key in specs:
                try:
                    specs[key] = int(specs[key]) + int(value)
                except (TypeError, ValueError):
                    pass
                continue
            if key not in specs:
                specs[key] = value

    network_functions = _network_functions_from_category(product.category_name)
    if network_functions and "network_functions" not in specs:
        specs["network_functions"] = network_functions

    checksum_source = {
        "icecat_id": product.icecat_id,
        "manufacturer": product.brand,
        "model": product.model,
        "part_number": product.part_number,
        "ean": product.ean,
        "description": product.summary,
        "image_url": product.image_url,
        "specs": specs,
        "extra_specs": extra_specs,
    }

    return MappedProduct(
        icecat_id=product.icecat_id,
        manufacturer=product.brand,
        model=product.model,
        part_number=_part_number_for_output(product.part_number, product.model),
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
        target_kind=target_kind,
        extra_specs=extra_specs,
    )
