# SPDX-License-Identifier: Apache-2.0
"""Web views for Icecat lookup, preview, creation, and Asset Type enrichment."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import TemplateView

from itambox.plugins import get_plugin_config
from itambox_plugin_icecat import PLUGIN_NAME
from itambox_plugin_icecat.client import IcecatError
from itambox_plugin_icecat.forms import IcecatEnrichForm, IcecatLookupForm
from itambox_plugin_icecat.models import IcecatProductLink
from itambox_plugin_icecat.services import (
    compute_enrichment_diff,
    create_asset_type_from_icecat,
    enrich_asset_type_from_icecat,
    lookup_product,
)


class IcecatOverviewView(LoginRequiredMixin, TemplateView):
    """Overview of Icecat configuration status and linked Asset Types."""

    template_name = "itambox_plugin_icecat/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["username"] = get_plugin_config(PLUGIN_NAME, "username", "")
        context["language"] = get_plugin_config(PLUGIN_NAME, "language", "en")
        context["download_images"] = get_plugin_config(PLUGIN_NAME, "download_images", True)
        context["app_key_configured"] = bool(get_plugin_config(PLUGIN_NAME, "app_key"))
        context["links"] = IcecatProductLink.objects.select_related(
            "asset_type",
            "asset_type__manufacturer",
            "last_synced_by",
        )[:50]
        context["can_add_assettype"] = self.request.user.has_perm("assets.add_assettype")
        return context


class IcecatLookupView(LoginRequiredMixin, TemplateView):
    """Look up a hardware model in Icecat, preview mapped specs, and create an AssetType."""

    template_name = "itambox_plugin_icecat/lookup.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.has_perm("assets.add_assettype"):
            raise PermissionDenied("You do not have permission to add Asset Types.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("form", IcecatLookupForm())
        context.setdefault("mapped", None)
        context.setdefault("error_message", "")
        return context

    def post(self, request, *args, **kwargs):
        form = IcecatLookupForm(request.POST)
        action = request.POST.get("action", "preview")
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))

        try:
            mapped = lookup_product(
                ean=form.cleaned_data["ean"],
                brand=form.cleaned_data["brand"],
                part_number=form.cleaned_data["part_number"],
                language=form.cleaned_data["language"],
            )
        except IcecatError as exc:
            return self.render_to_response(self.get_context_data(form=form, error_message=str(exc)))

        if action == "create":
            try:
                asset_type, _link = create_asset_type_from_icecat(mapped, user=request.user)
            except (PermissionDenied, ValidationError) as exc:
                return self.render_to_response(self.get_context_data(form=form, mapped=mapped, error_message=str(exc)))
            messages.success(
                request,
                f"Created Asset Type '{asset_type}' from Icecat (#{mapped.icecat_id}).",
            )
            return redirect(asset_type.get_absolute_url())

        return self.render_to_response(self.get_context_data(form=form, mapped=mapped))


class IcecatEnrichView(LoginRequiredMixin, TemplateView):
    """Preview and apply Icecat enrichment on an existing AssetType."""

    template_name = "itambox_plugin_icecat/enrich.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.has_perm("assets.change_assettype"):
            raise PermissionDenied("You do not have permission to change Asset Types.")
        return super().dispatch(request, *args, **kwargs)

    def _get_asset_type(self):
        from assets.models import AssetType

        return get_object_or_404(
            AssetType.objects.select_related("manufacturer"),
            pk=self.kwargs["pk"],
        )

    def _lookup_for_asset_type(self, asset_type, *, language: str = ""):
        link = IcecatProductLink.objects.filter(asset_type=asset_type).first()
        if link and link.icecat_id:
            return lookup_product(icecat_id=link.icecat_id, language=language or link.language)
        if asset_type.ean:
            return lookup_product(ean=asset_type.ean, language=language)
        if asset_type.part_number:
            return lookup_product(
                brand=asset_type.manufacturer.name,
                part_number=asset_type.part_number,
                language=language,
            )
        raise IcecatError("This Asset Type has neither an Icecat link, an EAN, nor a Part Number to look up.")

    def get(self, request, *args, **kwargs):
        asset_type = self._get_asset_type()
        form = IcecatEnrichForm(request.GET or None)
        mapped = None
        diffs = []
        error_message = ""
        try:
            mapped = self._lookup_for_asset_type(asset_type)
            diffs = compute_enrichment_diff(asset_type, mapped)
        except IcecatError as exc:
            error_message = str(exc)

        return self.render_to_response(
            self.get_context_data(
                asset_type=asset_type,
                form=form,
                mapped=mapped,
                diffs=diffs,
                error_message=error_message,
            )
        )

    def post(self, request, *args, **kwargs):
        asset_type = self._get_asset_type()
        form = IcecatEnrichForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(asset_type=asset_type, form=form))

        try:
            mapped = self._lookup_for_asset_type(
                asset_type,
                language=form.cleaned_data["language"],
            )
            link = enrich_asset_type_from_icecat(
                asset_type,
                mapped,
                user=request.user,
                overwrite=form.cleaned_data["overwrite"],
            )
        except (IcecatError, PermissionDenied, ValidationError) as exc:
            return self.render_to_response(
                self.get_context_data(
                    asset_type=asset_type,
                    form=form,
                    error_message=str(exc),
                )
            )

        messages.success(
            request,
            f"Synced Asset Type '{asset_type}' with Icecat (#{link.icecat_id}).",
        )
        return redirect(asset_type.get_absolute_url())
