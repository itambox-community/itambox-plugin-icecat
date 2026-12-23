# SPDX-License-Identifier: Apache-2.0
"""REST serializer for IcecatProductLink."""

from rest_framework import serializers

from itambox_plugin_icecat.models import IcecatProductLink


class IcecatProductLinkSerializer(serializers.ModelSerializer):
    class Meta:
        model = IcecatProductLink
        fields = [
            "id",
            "asset_type",
            "component",
            "icecat_id",
            "matched_by",
            "matched_value",
            "language",
            "image_url",
            "payload_checksum",
            "mapped_keys",
            "last_sync_status",
            "last_sync_error",
            "last_synced_at",
            "last_synced_by",
        ]
        read_only_fields = fields
