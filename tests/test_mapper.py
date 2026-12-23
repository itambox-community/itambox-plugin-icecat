# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the Icecat -> ITAMbox core specification mapper."""

import unittest

from itambox_plugin_icecat.client import IcecatFeature, IcecatProduct
from itambox_plugin_icecat.mapper import TARGET_ASSET_TYPE, TARGET_COMPONENT, map_icecat_product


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

        self.assertEqual(mapped.part_number, "21HD002UGE")
        self.assertEqual(mapped.target_kind, TARGET_ASSET_TYPE)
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

    def test_maps_extended_core_specs_and_choice_sets(self):
        product = _sample_product(
            [
                IcecatFeature(101, "Rack capacity", "1", "1U", unit="U"),
                IcecatFeature(102, "Number of HDD bays", "4", "4"),
                IcecatFeature(103, "Hot-swap", "Y", "Yes"),
                IcecatFeature(104, "USB 2.0 ports quantity", "4", "4"),
                IcecatFeature(105, "USB 3.2 Gen 1 (3.1 Gen 1) Type-A ports quantity", "2", "2"),
                IcecatFeature(106, "Power over Ethernet (PoE) ports quantity", "24", "24"),
                IcecatFeature(107, "Power over Ethernet (PoE) budget", "370", "370 W", unit="W"),
                IcecatFeature(108, "Ethernet LAN data rates", "10,100,1000", "10,100,1000 Mbit/s", unit="Mbit/s"),
                IcecatFeature(109, "Switching capacity", "56", "56 Gbit/s", unit="Gbit/s"),
                IcecatFeature(110, "AC input voltage", "100 - 240", "100 - 240 V", unit="V"),
                IcecatFeature(111, "Thermal Design Power (TDP)", "285", "285 W", unit="W"),
                IcecatFeature(112, "Output power", "900", "900 W", unit="W"),
                IcecatFeature(113, "Output apparent power", "1500", "1500 VA", unit="VA"),
                IcecatFeature(114, "Battery runtime", "4", "4 h", unit="h"),
                IcecatFeature(115, "Noise level", "35", "35 dB", unit="dB"),
                IcecatFeature(116, "Operating temperature (T-T)", "0 - 40", "0 - 40 °C", unit="°C"),
                IcecatFeature(117, "Management protocols", "HTTPS, SSH, SNMP v1/v2c/v3", "HTTPS, SSH, SNMP v1/v2c/v3"),
                IcecatFeature(118, "Certification", "CE, FCC, RoHS", "CE, FCC, RoHS"),
                IcecatFeature(119, "Country of origin", "Germany", "Germany"),
                IcecatFeature(120, "Print speed (black, normal quality, A4/US Letter)", "40", "40 ppm", unit="ppm"),
                IcecatFeature(121, "Number of analog inputs", "2", "2"),
                IcecatFeature(122, "Industrial protocols", "Modbus TCP, PROFINET", "Modbus TCP, PROFINET"),
                IcecatFeature(123, "Sensor type", "Temperature, Humidity", "Temperature, Humidity"),
                IcecatFeature(124, "80 PLUS certification", "Gold", "80 PLUS Gold"),
            ]
        )

        mapped = map_icecat_product(product)

        self.assertEqual(mapped.specs["rack_units"], "1")
        self.assertEqual(mapped.specs["drive_bay_count"], 4)
        self.assertTrue(mapped.specs["hot_swap_supported"])
        self.assertEqual(mapped.specs["usb_port_count"], 6)
        self.assertEqual(mapped.specs["poe_port_count"], 24)
        self.assertEqual(mapped.specs["poe_budget"], "370")
        self.assertEqual(mapped.specs["ethernet_speeds"], ["10m", "100m", "1g"])
        self.assertEqual(mapped.specs["switching_capacity"], "56")
        self.assertEqual(mapped.specs["input_voltage_min"], "100")
        self.assertEqual(mapped.specs["input_voltage_max"], "240")
        self.assertEqual(mapped.specs["power_consumption_max"], "285")
        self.assertEqual(mapped.specs["power_output"], "900")
        self.assertEqual(mapped.specs["apparent_power"], "1500")
        self.assertEqual(mapped.specs["battery_runtime"], 240)
        self.assertEqual(mapped.specs["acoustic_level"], "35")
        self.assertEqual(mapped.specs["operating_temperature_min"], "0")
        self.assertEqual(mapped.specs["operating_temperature_max"], "40")
        self.assertEqual(
            mapped.specs["management_protocols"],
            ["https", "ssh", "snmpv1", "snmpv2c", "snmpv3"],
        )
        self.assertEqual(mapped.specs["regulatory_certifications"], ["ce", "fcc"])
        self.assertEqual(mapped.specs["country_of_origin"], "DE")
        self.assertEqual(mapped.specs["print_speed"], "40")
        self.assertEqual(mapped.specs["analog_input_count"], 2)
        self.assertEqual(mapped.specs["industrial_protocols"], ["modbus_tcp", "profinet"])
        self.assertEqual(mapped.specs["sensor_types"], ["temperature", "humidity"])
        self.assertEqual(mapped.specs["energy_certifications"], ["80plus_gold"])
        self.assertEqual(mapped.skipped_features, ())

    def test_component_category_routes_to_component_and_keeps_extra_specs(self):
        product = _sample_product(
            [
                IcecatFeature(201, "Form factor", "Full-Height/Half-Length (FH/HL)", "Full-Height/Half-Length (FH/HL)"),
                IcecatFeature(202, "Thermal Design Power (TDP)", "285", "285 W", unit="W"),
                IcecatFeature(203, "Weight", "882", "882 g", unit="g"),
                IcecatFeature(204, "CUDA cores", "8448", "8448"),
                IcecatFeature(205, "Graphics card memory type", "GDDR6X", "GDDR6X"),
            ]
        )
        gpu_product = type(product)(**{**product.__dict__, "category_name": "Graphics Cards"})

        mapped = map_icecat_product(gpu_product)

        self.assertEqual(mapped.target_kind, TARGET_COMPONENT)
        self.assertEqual(mapped.suggested_category_slug, "gpu")
        self.assertEqual(mapped.specs["form_factor"], "module")
        self.assertEqual(mapped.specs["power_consumption_max"], "285")
        self.assertEqual(mapped.specs["weight"], "0.882")
        self.assertEqual(mapped.extra_specs["cuda_cores"], "8448")
        self.assertEqual(mapped.extra_specs["graphics_card_memory_type"], "GDDR6X")
        self.assertEqual(
            mapped.component_specs,
            {
                "form_factor": "module",
                "power_consumption_max": "285",
                "weight": "0.882",
                "cuda_cores": "8448",
                "graphics_card_memory_type": "GDDR6X",
            },
        )
        self.assertEqual(mapped.skipped_features, ("CUDA cores", "Graphics card memory type"))

    def test_model_name_brand_part_code_is_not_emitted_as_part_number(self):
        product = _sample_product([])
        gpu_product = type(product)(
            **{
                **product.__dict__,
                "category_name": "Graphics Cards",
                "model": "GeForce RTX 4070 Ti SUPER 16G VENTUS 2X OC",
                "part_number": "GEFORCE RTX 4070 TI SUPER 16G VENTUS 2X OC",
            }
        )

        mapped = map_icecat_product(gpu_product)

        self.assertEqual(mapped.part_number, "")

    def test_derives_network_functions_from_category(self):
        product = _sample_product([])
        mapped = map_icecat_product(type(product)(**{**product.__dict__, "category_name": "Network switches"}))

        self.assertEqual(mapped.specs["network_functions"], ["switch"])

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
