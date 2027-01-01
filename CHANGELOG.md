# Changelog

## 0.3.0 (Preview)

- Qualify against ITAMbox 1.4.0 and raise `itambox_range` to `>=1.1,<1.5`.
- Pin Plugin CI to ITAMbox `v1.4.0` (`945b87ea`) and `uv` `0.13.7`, matching the qualified host line.
- Compatibility confirmed without plugin code changes: the Stable plugin API manifest is unchanged between ITAMbox 1.3.0 and 1.4.0, and Icecat Component specifications render in the ITAMbox 1.4.0 Component detail view's Technical Specifications panel.

## 0.2.0 (Preview)

- Mark the plugin as an early-stage preview in the README and package metadata.
- Add `SECURITY.md`, report links, and the official Apache-2.0 license text; fix release/publish workflows for `itambox-plugin-icecat`.

- Render plugin pages inside ITAMbox `base_template`/`layout.html` and use `page_header`/`page_actions`, fixing empty pages and HTMX-boosted full-document responses.
- Match ITAMbox form markup and add the native barcode scanner overlay to the EAN/GTIN lookup field.
- Fix Asset Type image handling (`image`, not `model_image`) and create a valid manufacturer slug for new manufacturers.
- Expand the Icecat mapper across the ITAMbox Core Vocabulary (rack units, power, battery, display, printing, management, sensors, certifications and more) with unit/choice normalization and dropped model-name-only `BrandPartCode` values.
- Route component categories (GPU, RAM, SSD, HDD, CPU, NIC) to `inventory.Component` records with full JSON `specs`; keep other products as `assets.AssetType`.
- Add Component lookup, enrichment, detail panel, REST link field and link-target migration (`0002_component_link`).
- Raise the supported ITAMbox range to `>=1.1,<1.4`.
- Pin CI to ITAMbox `v1.3.0` (`21ce9213`) and `uv` `0.14.0`, matching the qualified host line.

## 0.1.0

- Initial implementation of `itambox-plugin-icecat`:
  - `IcecatProductLink` model, initial migration, permission target, and read-only REST API viewset.
  - Icecat JSON API client (`live.icecat.biz/api`) with EAN/GTIN, Brand + MPN, and Icecat ID lookup.
  - Fault-tolerant mapper from Icecat feature groups to ITAMbox core specification vocabulary with canonical unit normalization.
  - SSRF-hardened product image downloader (`images.icecat.biz` allowlist).
  - Lookup/create UI, Asset Type detail panel, and non-destructive enrichment workflow.
