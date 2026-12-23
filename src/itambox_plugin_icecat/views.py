# SPDX-License-Identifier: Apache-2.0
"""Web views for Icecat lookup, preview, creation, and enrichment."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import TemplateView

from itambox.plugins import get_plugin_config
from itambox_plugin_icecat import PLUGIN_NAME
from itambox_plugin_icecat.client import IcecatError
from itambox_plugin_icecat.forms import IcecatEnrichForm, IcecatLookupForm
from itambox_plugin_icecat.mapper import TARGET_COMPONENT
from itambox_plugin_icecat.models import IcecatProductLink
from itambox_plugin_icecat.services import (
    compute_component_enrichment_diff,
    compute_enrichment_diff,
    create_asset_type_from_icecat,
    create_component_from_icecat,
    enrich_asset_type_from_icecat,
    enrich_component_from_icecat,
    lookup_product,
)


class IcecatOverviewView(LoginRequiredMixin, TemplateView):
    """Overview of Icecat configuration status and linked catalogue items."""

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
            "component",
            "component__manufacturer",
            "last_synced_by",
        )[:50]
        context["can_lookup"] = self.request.user.has_perm(
            "assets.add_assettype"
        ) or self.request.user.has_perm("inventory.add_component")
        return context


class IcecatLookupView(LoginRequiredMixin, TemplateView):
    """Look up a hardware product in Icecat, preview mapped data, and create the item."""

    template_name = "itambox_plugin_icecat/lookup.html"

    def _can_lookup(self, user) -> bool:
        return user.has_perm("assets.add_assettype") or user.has_perm("inventory.add_component")

    def _can_create(self, user, mapped) -> bool:
        if mapped is None:
            return False
        if mapped.target_kind == TARGET_COMPONENT:
            return user.has_perm("inventory.add_component")
        return user.has_perm("assets.add_assettype")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not self._can_lookup(request.user):
            raise PermissionDenied("You do not have permission to add Asset Types or Components.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("form", IcecatLookupForm())
        context.setdefault("mapped", None)
        context.setdefault("error_message", "")
        context.setdefault(
            "can_create_mapped",
            self._can_create(self.request.user, context.get("mapped")),
        )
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
                if mapped.target_kind == TARGET_COMPONENT:
                    item, _link = create_component_from_icecat(mapped, user=request.user)
                    item_label = "Component"
                else:
                    item, _link = create_asset_type_from_icecat(mapped, user=request.user)
                    item_label = "Asset Type"
            except (PermissionDenied, ValidationError) as exc:
                return self.render_to_response(
                    self.get_context_data(
                        form=form,
                        mapped=mapped,
                        error_message=str(exc),
                        can_create_mapped=self._can_create(request.user, mapped),
                    )
                )
            messages.success(
                request,
                f"Created {item_label} '{item}' from Icecat (#{mapped.icecat_id}).",
            )
            return redirect(item.get_absolute_url())

        return self.render_to_response(
            self.get_context_data(
                form=form,
                mapped=mapped,
                can_create_mapped=self._can_create(request.user, mapped),
            )
        )


class _IcecatEnrichViewBase(LoginRequiredMixin, TemplateView):
    """Shared preview/apply flow for an existing catalogue item linked to Icecat."""

    template_name = "itambox_plugin_icecat/enrich.html"
    target_label = "Item"
    change_permission = ""

    def _get_target(self):
        raise NotImplementedError

    def _link_for(self, target):
        raise NotImplementedError

    def _compute_diff(self, target, mapped):
        raise NotImplementedError

    def _enrich(self, target, mapped, *, user, overwrite):
        raise NotImplementedError

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.has_perm(self.change_permission):
            raise PermissionDenied(f"You do not have permission to change {self.target_label}s.")
        return super().dispatch(request, *args, **kwargs)

    def _lookup_for_target(self, target, *, language: str = ""):
        link = self._link_for(target)
        if link and link.icecat_id:
            return lookup_product(icecat_id=link.icecat_id, language=language or link.language)
        if target.ean:
            return lookup_product(ean=target.ean, language=language)
        if target.part_number:
            return lookup_product(
                brand=target.manufacturer.name,
                part_number=target.part_number,
                language=language,
            )
        raise IcecatError(
            f"This {self.target_label} has neither an Icecat link, an EAN, nor a Part Number to look up."
        )

    def get(self, request, *args, **kwargs):
        target = self._get_target()
        form = IcecatEnrichForm(request.GET or None)
        mapped = None
        diffs = []
        error_message = ""
        try:
            mapped = self._lookup_for_target(target)
            diffs = self._compute_diff(target, mapped)
        except IcecatError as exc:
            error_message = str(exc)

        return self.render_to_response(
            self.get_context_data(
                target=target,
                target_label=self.target_label,
                form=form,
                mapped=mapped,
                diffs=diffs,
                error_message=error_message,
            )
        )

    def post(self, request, *args, **kwargs):
        target = self._get_target()
        form = IcecatEnrichForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(
                self.get_context_data(target=target, target_label=self.target_label, form=form)
            )

        try:
            mapped = self._lookup_for_target(
                target,
                language=form.cleaned_data["language"],
            )
            link = self._enrich(
                target,
                mapped,
                user=request.user,
                overwrite=form.cleaned_data["overwrite"],
            )
        except (IcecatError, PermissionDenied, ValidationError) as exc:
            return self.render_to_response(
                self.get_context_data(
                    target=target,
                    target_label=self.target_label,
                    form=form,
                    error_message=str(exc),
                )
            )

        messages.success(
            request,
            f"Synced {self.target_label} '{target}' with Icecat (#{link.icecat_id}).",
        )
        return redirect(target.get_absolute_url())


class IcecatEnrichView(_IcecatEnrichViewBase):
    """Preview and apply Icecat enrichment on an existing Asset Type."""

    target_label = "Asset Type"
    change_permission = "assets.change_assettype"

    def _get_target(self):
        from assets.models import AssetType

        return get_object_or_404(
            AssetType.objects.select_related("manufacturer"),
            pk=self.kwargs["pk"],
        )

    def _link_for(self, target):
        return IcecatProductLink.objects.filter(asset_type=target).first()

    def _compute_diff(self, target, mapped):
        return compute_enrichment_diff(target, mapped)

    def _enrich(self, target, mapped, *, user, overwrite):
        return enrich_asset_type_from_icecat(
            target,
            mapped,
            user=user,
            overwrite=overwrite,
        )


class IcecatComponentEnrichView(_IcecatEnrichViewBase):
    """Preview and apply Icecat enrichment on an existing inventory Component."""

    target_label = "Component"
    change_permission = "inventory.change_component"

    def _get_target(self):
        from inventory.models import Component

        return get_object_or_404(
            Component.objects.select_related("manufacturer"),
            pk=self.kwargs["pk"],
        )

    def _link_for(self, target):
        return IcecatProductLink.objects.filter(component=target).first()

    def _compute_diff(self, target, mapped):
        return compute_component_enrichment_diff(target, mapped)

    def _enrich(self, target, mapped, *, user, overwrite):
        return enrich_component_from_icecat(
            target,
            mapped,
            user=user,
            overwrite=overwrite,
        )
