# SPDX-License-Identifier: Apache-2.0
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0001_baseline"),
        ("itambox_plugin_icecat", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="icecatproductlink",
            name="asset_type",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="icecat_link",
                to="assets.assettype",
            ),
        ),
        migrations.AddField(
            model_name="icecatproductlink",
            name="component",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="icecat_link",
                to="inventory.component",
            ),
        ),
        migrations.AddConstraint(
            model_name="icecatproductlink",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(asset_type__isnull=False, component__isnull=True)
                    | models.Q(asset_type__isnull=True, component__isnull=False)
                ),
                name="icecat_product_link_exactly_one_target",
            ),
        ),
    ]
