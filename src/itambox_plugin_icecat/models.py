# SPDX-License-Identifier: Apache-2.0
"""Stateful link model tracking Icecat provenance and sync state per AssetType."""

from django.conf import settings
from django.db import models
from django.db.models import Q


class IcecatProductLink(models.Model):
    """Links an ITAMbox AssetType or Component to its Icecat product record."""

    MATCHED_BY_EAN = "ean"
    MATCHED_BY_MPN = "mpn"
    MATCHED_BY_ICECAT_ID = "icecat_id"
    MATCHED_BY_CHOICES = [
        (MATCHED_BY_EAN, "EAN / GTIN"),
        (MATCHED_BY_MPN, "Brand + MPN"),
        (MATCHED_BY_ICECAT_ID, "Icecat ID"),
    ]

    STATUS_SYNCED = "synced"
    STATUS_NOT_FOUND = "not_found"
    STATUS_ERROR = "error"
    STATUS_CHOICES = [
        (STATUS_SYNCED, "Synced"),
        (STATUS_NOT_FOUND, "Not found"),
        (STATUS_ERROR, "Error"),
    ]

    asset_type = models.OneToOneField(
        "assets.AssetType",
        on_delete=models.CASCADE,
        related_name="icecat_link",
        null=True,
        blank=True,
    )
    component = models.OneToOneField(
        "inventory.Component",
        on_delete=models.CASCADE,
        related_name="icecat_link",
        null=True,
        blank=True,
    )
    icecat_id = models.CharField(max_length=64, db_index=True)
    matched_by = models.CharField(
        max_length=16,
        choices=MATCHED_BY_CHOICES,
        default=MATCHED_BY_EAN,
    )
    matched_value = models.CharField(max_length=255, blank=True, default="")
    language = models.CharField(max_length=16, default="en")
    image_url = models.URLField(max_length=500, blank=True, default="")
    payload_checksum = models.CharField(max_length=64, blank=True, default="")
    mapped_keys = models.JSONField(default=list, blank=True)
    last_sync_status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=STATUS_SYNCED,
    )
    last_sync_error = models.CharField(max_length=255, blank=True, default="")
    last_synced_at = models.DateTimeField(auto_now=True)
    last_synced_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ("-last_synced_at", "icecat_id")
        verbose_name = "Icecat product link"
        verbose_name_plural = "Icecat product links"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(asset_type__isnull=False, component__isnull=True)
                    | Q(asset_type__isnull=True, component__isnull=False)
                ),
                name="icecat_product_link_exactly_one_target",
            ),
        ]

    @property
    def target(self):
        return self.asset_type if self.asset_type_id else self.component

    @property
    def target_kind(self) -> str:
        return "asset_type" if self.asset_type_id else "component"

    def __str__(self):
        return f"Icecat #{self.icecat_id} -> {self.target}"
