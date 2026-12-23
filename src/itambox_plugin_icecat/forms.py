# SPDX-License-Identifier: Apache-2.0
"""Forms for Icecat lookup and Asset Type enrichment."""

from django import forms


class IcecatLookupForm(forms.Form):
    """Input form for looking up a hardware model in Icecat."""

    ean = forms.CharField(
        label="EAN / GTIN",
        max_length=14,
        required=False,
        help_text="Preferred identifier. Scans or 13/14-digit barcodes.",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "id": "barcode-scan-input",
                "inputmode": "numeric",
                "autocomplete": "off",
                "autocapitalize": "off",
                "spellcheck": "false",
                "placeholder": "Scan or enter EAN / GTIN",
            }
        ),
    )
    brand = forms.CharField(
        label="Manufacturer / Brand",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off"}),
    )
    part_number = forms.CharField(
        label="Part Number (MPN / SKU)",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off"}),
    )
    language = forms.CharField(
        label="Language",
        max_length=16,
        required=False,
        help_text="Leave blank to use the configured default language.",
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off", "placeholder": "en"}),
    )

    def clean(self):
        cleaned = super().clean()
        ean = (cleaned.get("ean") or "").strip()
        brand = (cleaned.get("brand") or "").strip()
        part_number = (cleaned.get("part_number") or "").strip()
        if not ean and not (brand and part_number):
            raise forms.ValidationError("Enter either an EAN/GTIN or both Manufacturer and Part Number.")
        return cleaned


class IcecatEnrichForm(forms.Form):
    """Confirmation form for enriching an existing Asset Type."""

    overwrite = forms.BooleanField(
        label="Overwrite existing non-empty values",
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    language = forms.CharField(
        label="Language",
        max_length=16,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off", "placeholder": "en"}),
    )
