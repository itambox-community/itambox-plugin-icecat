# SPDX-License-Identifier: Apache-2.0
"""Host-authorized read-only API viewset for Icecat product links."""

from itambox.api.viewsets import ITAMBoxReadOnlyModelViewSet
from itambox_plugin_icecat.models import IcecatProductLink
from itambox_plugin_icecat.serializers import IcecatProductLinkSerializer


class IcecatProductLinkViewSet(ITAMBoxReadOnlyModelViewSet):
    queryset = IcecatProductLink.objects.select_related(
        "asset_type",
        "component",
        "last_synced_by",
    ).all()
    serializer_class = IcecatProductLinkSerializer


viewsets = [("links", IcecatProductLinkViewSet, "icecat-links")]
