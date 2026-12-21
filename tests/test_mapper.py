# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the Icecat -> ITAMbox core specification mapper."""

import unittest

from itambox_plugin_icecat.client import IcecatFeature, IcecatProduct
from itambox_plugin_icecat.mapper import map_icecat_product


def _sample_product(features):
    return IcecatProduct(
        icecat_id="99999",
        brand="Lenovo",
        model="ThinkPad T14 Gen 4",
        title="Lenovo ThinkPad T14 Gen 4",
        part_number="21HD002UGE",
        ean="0196804999999",
        category_name="Notebooks",
        summary="14-inch business laptop",
        image_url="https://images.icecat.biz/img/gallery/99999.jpg",
        language="en",
        matched_by="ean",
        matched_value="0196804999999",
        features=tuple(features),
    )


class IcecatMapperTests(unittest.TestCase):
    def test_maps_core_specs_and_normalizes_units(self):
        product = _sample_product(
            [
                IcecatFeature(1, "Form factor", "Clamshell", "Clamshell"),
                IcecatFeature(2, "Processor model", "i7-1355U", "i7-1355U"),
                IcecatFeature(3, "Processor cores", "10", "10"),
                IcecatFeature(4, "Internal memory", "16", "16 GB", unit="GB"),
                IcecatFeature(5, "Internal memory type", "LPDDR5-SDRAM", "LPDDR5-SDRAM"),
                IcecatFeature(6, "Total storage capacity", "1", "1 TB", unit="TB"),
                IcecatFeature(7, "Storage media", "SSD", "SSD"),
                IcecatFeature(8, "SSD interface", "PCI Express 4.0, NVMe", "NVMe"),
                IcecatFeature(9, "Display diagonal", "35.6", "35.6 cm", unit="cm"),
                IcecatFeature(10, "Display resolution", "1920 x 1200 pixels", "1920 x 1200 pixels"),
                IcecatFeature(11, "Touchscreen", "N", "No"),
                IcecatFeature(12, "Weight", "1320", "1320 g", unit="g"),
                IcecatFeature(13, "Battery capacity", "52500", "52500 mWh", unit="mWh"),
                IcecatFeature(14, "Power consumption (max)", "65", "65 W", unit="W"),
                IcecatFeature(15, "Ethernet LAN (RJ-45) ports", "1", "1"),
                IcecatFeature(16, "Wi-Fi standards", "Wi-Fi 6E (802.11ax), 802.11ac", "Wi-Fi 6E (802.11ax), 802.11ac"),
                IcecatFeature(17, "Operating system installed", "Windows 11 Pro", "Windows 11 Pro"),
                IcecatFeature(18, "RoHS compliance", "Y", "Yes"),
                IcecatFeature(19, "International Protection (IP) code", "IP55", "IP55"),
                IcecatFeature(20, "Marketing tagline", "Built for speed", "Built for speed"),
            ]
        )

        mapped = map_icecat_product(product)

        self.assertEqual(mapped.suggested_category_slug, "laptops")
        self.assertEqual(mapped.specs["form_factor"], "notebook")
        self.assertEqual(mapped.specs["processor_model"], "i7-1355U")
        self.assertEqual(mapped.specs["core_count"], 10)
        self.assertEqual(mapped.specs["memory_capacity"], "16")
        self.assertEqual(mapped.specs["memory_type"], "lpddr5")
        self.assertEqual(mapped.specs["storage_capacity"], "1024")
        self.assertEqual(mapped.specs["storage_medium"], "ssd")
        self.assertEqual(mapped.specs["storage_interface"], "nvme")
        self.assertEqual(mapped.specs["display_size"], "14.02")
        self.assertEqual(mapped.specs["display_resolution"], "1920x1200")
        self.assertFalse(mapped.specs["touch_supported"])
        self.assertEqual(mapped.specs["weight"], "1.32")
        self.assertEqual(mapped.specs["battery_capacity"], "52.5")
        self.assertEqual(mapped.specs["power_consumption_max"], "65")
        self.assertEqual(mapped.specs["ethernet_port_count"], 1)
        self.assertEqual(mapped.specs["wifi_standards"], ["802_11ac", "802_11ax"])
        self.assertEqual(mapped.specs["operating_system_family"], "windows")
        self.assertTrue(mapped.specs["rohs_compliant"])
        self.assertEqual(mapped.specs["ip_rating"], "IP55")
        self.assertEqual(mapped.skipped_features, ("Marketing tagline",))
        self.assertEqual(len(mapped.payload_checksum), 64)

    def test_unparseable_values_are_skipped_gracefully(self):
        product = _sample_product(
            [
                IcecatFeature(1, "Internal memory", "lots", "lots"),
                IcecatFeature(2, "Display resolution", "Full HD", "Full HD"),
                IcecatFeature(3, "Weight", "lightweight", "lightweight"),
            ]
        )

        mapped = map_icecat_product(product)

        self.assertEqual(mapped.specs, {})
        self.assertEqual(
            mapped.skipped_features,
            ("Internal memory", "Display resolution", "Weight"),
        )
