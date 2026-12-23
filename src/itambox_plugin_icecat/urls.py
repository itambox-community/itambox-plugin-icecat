# SPDX-License-Identifier: Apache-2.0
"""URL routes mounted below /plugins/icecat/."""

from django.urls import path

from itambox_plugin_icecat.views import (
    IcecatComponentEnrichView,
    IcecatEnrichView,
    IcecatLookupView,
    IcecatOverviewView,
)

app_name = "itambox_plugin_icecat"

urlpatterns = [
    path("", IcecatOverviewView.as_view(), name="overview"),
    path("lookup/", IcecatLookupView.as_view(), name="lookup"),
    path("asset-types/<int:pk>/enrich/", IcecatEnrichView.as_view(), name="enrich"),
    path("components/<int:pk>/enrich/", IcecatComponentEnrichView.as_view(), name="component-enrich"),
]
