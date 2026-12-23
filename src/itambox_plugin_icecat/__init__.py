# SPDX-License-Identifier: Apache-2.0
"""ITAMbox Icecat plugin package and host-discovered manifest."""

from itambox.plugins import PluginConfig

__version__ = "0.2.0"
PLUGIN_NAME = "itambox_plugin_icecat"


class IcecatPluginConfig(PluginConfig):
    """Manifest for the ITAMbox Icecat product lookup and enrichment plugin."""

    name = PLUGIN_NAME
    verbose_name = "Icecat Product Lookup"
    description = "Create and enrich Asset Types and Components from Open/Full Icecat product data."
    version = __version__
    author = "ITAMbox Community"
    itambox_range = ">=1.1,<1.4"
    base_url = "icecat"
    settings_schema = {
        "username": {"type": "str", "required": True},
        "app_key": {"type": "str", "secret": True},
        "language": {"type": "str", "default": "en"},
        "download_images": {"type": "bool", "default": True},
        "timeout_seconds": {"type": "int", "default": 10},
    }


config = IcecatPluginConfig
