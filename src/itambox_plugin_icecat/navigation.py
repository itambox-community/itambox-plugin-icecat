# SPDX-License-Identifier: Apache-2.0
"""Navigation item contributed to the shared Plugins sidebar menu."""

from itambox.plugins.navigation import PluginNavigationItem


class IcecatNavigationItem(PluginNavigationItem):
    link = "plugins:itambox_plugin_icecat:overview"
    link_text = "Icecat Lookup"
    auth_required = True


menu_items = [IcecatNavigationItem]
