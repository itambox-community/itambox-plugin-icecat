# SPDX-License-Identifier: Apache-2.0
"""AssetType detail panel and sync button registered via PluginTemplateContent."""

from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html

from itambox.plugins.views import PluginTemplateContent
from itambox_plugin_icecat.models import IcecatProductLink


class AssetTypeIcecatContent(PluginTemplateContent):
    """Adds Icecat sync status panel and action button to AssetType detail pages."""

    models = ["assets.assettype"]

    def head(self):
        return format_html(
            '<link rel="stylesheet" href="{}">',
            static("itambox_plugin_icecat/plugin.css"),
        )

    def buttons(self):
        asset_type = self.context.get("object")
        request = self.context.get("request")
        if asset_type is None or not getattr(asset_type, "pk", None):
            return ""
        if request is not None and not request.user.has_perm("assets.change_assettype"):
            return ""
        url = reverse("plugins:itambox_plugin_icecat:enrich", kwargs={"pk": asset_type.pk})
        return format_html(
            '<a href="{}" class="btn btn-outline-primary">'
            '<i class="mdi mdi-cloud-sync-outline me-1"></i>Sync from Icecat'
            "</a>",
            url,
        )

    def right_panel(self):
        asset_type = self.context.get("object")
        if asset_type is None or not getattr(asset_type, "pk", None):
            return ""
        link = IcecatProductLink.objects.filter(asset_type_id=asset_type.pk).first()
        request = self.context.get("request")
        can_change = request is None or request.user.has_perm("assets.change_assettype")
        enrich_url = reverse("plugins:itambox_plugin_icecat:enrich", kwargs={"pk": asset_type.pk}) if can_change else ""
        return render_to_string(
            "itambox_plugin_icecat/assettype_panel.html",
            {
                "asset_type": asset_type,
                "link": link,
                "enrich_url": enrich_url,
            },
        )


template_extensions = [AssetTypeIcecatContent]
