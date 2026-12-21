# SPDX-License-Identifier: Apache-2.0
"""Domain services connecting Icecat lookups to ITAMbox AssetTypes and IcecatProductLink."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from itambox.plugins import get_plugin_config
from itambox_plugin_icecat import PLUGIN_NAME
from itambox_plugin_icecat.client import IcecatClient, IcecatError
from itambox_plugin_icecat.images import ImageDownloadError, download_icecat_image
from itambox_plugin_icecat.mapper import MappedProduct, map_icecat_product
from itambox_plugin_icecat.models import IcecatProductLink


@dataclass(frozen=True)
class FieldDiff:
    """Comparison between an existing AssetType value and an Icecat candidate."""

    kind: str  # "native" or "spec"
    key: str
    current_value: Any
    proposed_value: Any
    is_empty: bool


def build_client_from_config() -> IcecatClient:
    """Instantiate an ``IcecatClient`` from validated plugin settings."""
    return IcecatClient(
        username=get_plugin_config(PLUGIN_NAME, "username", ""),
        app_key=get_plugin_config(PLUGIN_NAME, "app_key", ""),
        language=get_plugin_config(PLUGIN_NAME, "language", "en"),
        timeout_seconds=get_plugin_config(PLUGIN_NAME, "timeout_seconds", 10),
    )


def lookup_product(
    *,
    ean: str = "",
    brand: str = "",
    part_number: str = "",
    icecat_id: str = "",
    language: str = "",
    client: IcecatClient | None = None,
) -> MappedProduct:
    """Look up a product in Icecat and return its mapped ITAMbox representation."""
    api_client = client or build_client_from_config()
    lang = (language or "").strip() or None
    if icecat_id.strip():
        raw = api_client.lookup_by_id(icecat_id, language=lang)
    elif ean.strip():
        raw = api_client.lookup_by_ean(ean, language=lang)
    elif brand.strip() and part_number.strip():
        raw = api_client.lookup_by_mpn(brand, part_number, language=lang)
    else:
        raise IcecatError("Provide an EAN/GTIN, a Brand + Part Number, or an Icecat ID.")
    return map_icecat_product(raw)


def compute_enrichment_diff(asset_type, mapped: MappedProduct) -> list[FieldDiff]:
    """Compute a field-by-field preview comparing ``asset_type`` with ``mapped``."""
    diffs: list[FieldDiff] = []
    for field_name in ("part_number", "ean", "description"):
        proposed = getattr(mapped, field_name, "")
        if not proposed:
            continue
        current = getattr(asset_type, field_name, "") or ""
        if current != proposed:
            diffs.append(
                FieldDiff(
                    kind="native",
                    key=field_name,
                    current_value=current,
                    proposed_value=proposed,
                    is_empty=not bool(current),
                )
            )

    current_specs = dict(getattr(asset_type, "custom_field_data", None) or {})
    for spec_key, proposed in sorted(mapped.specs.items()):
        current = current_specs.get(spec_key)
        is_empty = current in (None, "", [])
        if current != proposed:
            diffs.append(
                FieldDiff(
                    kind="spec",
                    key=spec_key,
                    current_value=current,
                    proposed_value=proposed,
                    is_empty=is_empty,
                )
            )
    return diffs


def _attach_fieldsets_for_specs(asset_type, spec_keys: list[str]) -> None:
    """Ensure core fieldsets owning ``spec_keys`` are composed onto ``asset_type``."""
    if not spec_keys:
        return
    from assets.models import AssetTypeFieldset
    from extras.models import CustomFieldset

    existing_ids = set(AssetTypeFieldset.objects.filter(asset_type=asset_type).values_list("fieldset_id", flat=True))
    next_position = AssetTypeFieldset.objects.filter(asset_type=asset_type).count() + 1
    matching_fieldsets = (
        CustomFieldset.objects.filter(
            field_memberships__custom_field__name__in=spec_keys,
        )
        .distinct()
        .order_by("id")
    )
    for fieldset in matching_fieldsets:
        if fieldset.pk in existing_ids:
            continue
        AssetTypeFieldset.objects.create(
            asset_type=asset_type,
            fieldset=fieldset,
            position=next_position,
        )
        existing_ids.add(fieldset.pk)
        next_position += 1


def _maybe_attach_image(
    asset_type,
    mapped: MappedProduct,
    *,
    previous_image_url: str = "",
    download_image: bool | None = None,
    opener=None,
) -> str:
    """Download and save ``model_image`` when enabled and needed; return saved URL."""
    should_download = (
        get_plugin_config(PLUGIN_NAME, "download_images", True) if download_image is None else download_image
    )
    if not should_download or not mapped.image_url:
        return previous_image_url
    if asset_type.model_image and mapped.image_url == previous_image_url:
        return previous_image_url
    try:
        filename, content = download_icecat_image(
            mapped.image_url,
            icecat_id=mapped.icecat_id,
            timeout_seconds=get_plugin_config(PLUGIN_NAME, "timeout_seconds", 10),
            opener=opener,
        )
    except ImageDownloadError:
        return previous_image_url
    asset_type.model_image.save(filename, content, save=True)
    return mapped.image_url


def create_asset_type_from_icecat(
    mapped: MappedProduct,
    *,
    user,
    category=None,
    download_image: bool | None = None,
    opener=None,
):
    """Create a new ``AssetType`` and its ``IcecatProductLink`` from ``mapped``."""
    if user is None or not user.has_perm("assets.add_assettype"):
        raise PermissionDenied("You do not have permission to add Asset Types.")
    if not mapped.manufacturer or not mapped.model:
        raise ValidationError("Icecat product is missing manufacturer or model name.")

    from assets.models import AssetType, Category, Manufacturer

    manufacturer = (
        Manufacturer.objects.filter(name=mapped.manufacturer).first()
        or Manufacturer.objects.filter(name__iexact=mapped.manufacturer).first()
        or Manufacturer.objects.filter(slug=mapped.manufacturer.lower()).first()
    )
    if manufacturer is None:
        if not user.has_perm("assets.add_manufacturer"):
            raise PermissionDenied(
                f"Manufacturer '{mapped.manufacturer}' does not exist and you lack assets.add_manufacturer."
            )
        manufacturer = Manufacturer.objects.create(name=mapped.manufacturer)

    if AssetType.objects.filter(manufacturer=manufacturer, model__iexact=mapped.model).exists():
        raise ValidationError(f"Asset Type '{manufacturer.name} {mapped.model}' already exists. Use enrich instead.")

    resolved_category = category
    if resolved_category is None and mapped.suggested_category_slug:
        resolved_category = Category.objects.filter(slug=mapped.suggested_category_slug).first()

    with transaction.atomic():
        asset_type = AssetType.objects.create(
            manufacturer=manufacturer,
            model=mapped.model,
            part_number=mapped.part_number,
            ean=mapped.ean,
            category=resolved_category,
            description=mapped.description,
            custom_field_data=dict(mapped.specs),
        )
        _attach_fieldsets_for_specs(asset_type, sorted(mapped.specs.keys()))
        saved_image_url = _maybe_attach_image(
            asset_type,
            mapped,
            download_image=download_image,
            opener=opener,
        )
        link = IcecatProductLink.objects.create(
            asset_type=asset_type,
            icecat_id=mapped.icecat_id,
            matched_by=mapped.matched_by,
            matched_value=mapped.matched_value,
            language=mapped.language,
            image_url=saved_image_url,
            payload_checksum=mapped.payload_checksum,
            mapped_keys=sorted(mapped.specs.keys()),
            last_sync_status=IcecatProductLink.STATUS_SYNCED,
            last_sync_error="",
            last_synced_by=user if getattr(user, "is_authenticated", False) else None,
        )
    return asset_type, link


def enrich_asset_type_from_icecat(
    asset_type,
    mapped: MappedProduct,
    *,
    user,
    overwrite: bool = False,
    download_image: bool | None = None,
    opener=None,
) -> IcecatProductLink:
    """Enrich an existing ``AssetType`` from ``mapped`` and upsert its ``IcecatProductLink``."""
    if user is None or not user.has_perm("assets.change_assettype"):
        raise PermissionDenied("You do not have permission to change Asset Types.")

    existing_link = IcecatProductLink.objects.filter(asset_type=asset_type).first()
    previous_image_url = existing_link.image_url if existing_link else ""

    update_fields: list[str] = []
    for field_name in ("part_number", "ean", "description"):
        proposed = getattr(mapped, field_name, "")
        if not proposed:
            continue
        current = getattr(asset_type, field_name, "") or ""
        if overwrite or not current:
            if current != proposed:
                setattr(asset_type, field_name, proposed)
                update_fields.append(field_name)

    current_specs = dict(asset_type.custom_field_data or {})
    added_or_updated_keys: list[str] = []
    for spec_key, proposed in mapped.specs.items():
        current = current_specs.get(spec_key)
        if overwrite or current in (None, "", []):
            if current != proposed:
                current_specs[spec_key] = proposed
                added_or_updated_keys.append(spec_key)

    if added_or_updated_keys:
        asset_type.custom_field_data = current_specs
        update_fields.append("custom_field_data")

    with transaction.atomic():
        if update_fields:
            asset_type.save(update_fields=[*update_fields, "updated_at"])
        _attach_fieldsets_for_specs(asset_type, sorted(mapped.specs.keys()))
        saved_image_url = _maybe_attach_image(
            asset_type,
            mapped,
            previous_image_url=previous_image_url,
            download_image=download_image,
            opener=opener,
        )
        link, _ = IcecatProductLink.objects.update_or_create(
            asset_type=asset_type,
            defaults={
                "icecat_id": mapped.icecat_id,
                "matched_by": mapped.matched_by,
                "matched_value": mapped.matched_value,
                "language": mapped.language,
                "image_url": saved_image_url,
                "payload_checksum": mapped.payload_checksum,
                "mapped_keys": sorted(mapped.specs.keys()),
                "last_sync_status": IcecatProductLink.STATUS_SYNCED,
                "last_sync_error": "",
                "last_synced_by": user if getattr(user, "is_authenticated", False) else None,
            },
        )
    return link
