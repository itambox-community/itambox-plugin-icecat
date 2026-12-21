# Changelog

## 0.1.0 (Unreleased)

- Initial implementation of `itambox-plugin-icecat`:
  - `IcecatProductLink` model, initial migration, permission target, and read-only REST API viewset.
  - Icecat JSON API client (`live.icecat.biz/api`) with EAN/GTIN, Brand + MPN, and Icecat ID lookup.
  - Fault-tolerant mapper from Icecat feature groups to ITAMbox core specification vocabulary with canonical unit normalization.
  - SSRF-hardened product image downloader (`images.icecat.biz` allowlist).
  - Lookup/create UI, Asset Type detail panel, and non-destructive enrichment workflow.
