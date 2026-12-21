# SPDX-License-Identifier: Apache-2.0
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("assets", "0001_baseline"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="IcecatProductLink",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("icecat_id", models.CharField(db_index=True, max_length=64)),
                (
                    "matched_by",
                    models.CharField(
                        choices=[
                            ("ean", "EAN / GTIN"),
                            ("mpn", "Brand + MPN"),
                            ("icecat_id", "Icecat ID"),
                        ],
                        default="ean",
                        max_length=16,
                    ),
                ),
                ("matched_value", models.CharField(blank=True, default="", max_length=255)),
                ("language", models.CharField(default="en", max_length=16)),
                ("image_url", models.URLField(blank=True, default="", max_length=500)),
                ("payload_checksum", models.CharField(blank=True, default="", max_length=64)),
                ("mapped_keys", models.JSONField(blank=True, default=list)),
                (
                    "last_sync_status",
                    models.CharField(
                        choices=[
                            ("synced", "Synced"),
                            ("not_found", "Not found"),
                            ("error", "Error"),
                        ],
                        default="synced",
                        max_length=16,
                    ),
                ),
                ("last_sync_error", models.CharField(blank=True, default="", max_length=255)),
                ("last_synced_at", models.DateTimeField(auto_now=True)),
                (
                    "asset_type",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="icecat_link",
                        to="assets.assettype",
                    ),
                ),
                (
                    "last_synced_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Icecat product link",
                "verbose_name_plural": "Icecat product links",
                "ordering": ("-last_synced_at", "icecat_id"),
            },
        ),
    ]
