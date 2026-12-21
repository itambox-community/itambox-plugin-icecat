# SPDX-License-Identifier: Apache-2.0
"""Add an optional notes column to exercise plugin upgrades with migrations."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("itambox_plugin_reference", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="referenceentry",
            name="notes",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
    ]
