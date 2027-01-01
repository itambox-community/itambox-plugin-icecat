# itambox-plugin-icecat

> **Preview plugin:** This is an early-stage preview (alpha). Its models, database migrations, UI, and Icecat mappings may change in incompatible ways. Validate backups before using it for production asset data.

ITAMbox community plugin for looking up, creating, and enriching hardware catalogue items from the [Icecat](https://icecat.biz/) JSON API (Open Icecat free tier and Full Icecat). Devices become **Asset Types**; modular parts (GPUs, RAM, SSDs, HDDs, CPUs, NICs) become inventory **Components**.

**Compatibility:** ITAMbox `>=1.1,<1.5` (qualified against ITAMbox 1.4.0).

## Features

- **Stateful product links (`IcecatProductLink`):** tracks `icecat_id`, match source (`ean`, `mpn`, `icecat_id`), language, payload checksum, mapped specification keys, and sync status for either an `AssetType` or a `Component`.
- **Lookup & Preview UI (`/plugins/icecat/`):** look up hardware by **EAN/GTIN** or **Brand + Part Number (MPN)**, review mapped specifications, and create the matching ITAMbox catalogue item.
- **Category-aware target:** Icecat categories for graphics cards, memory modules, solid-state drives, hard drives, processors, and network cards create `inventory.Component` records with the full Icecat feature set stored in `specs` JSON. Other categories create `assets.AssetType` records with Core Vocabulary custom fields.
- **Detail Integration:** adds an **Icecat Sync** panel and **Sync from Icecat** action to Asset Type and Component detail views for one-click re-sync / enrichment (non-destructive by default: fills empty fields unless overwrite is opted in).
- **Safe Image Downloads:** optional download of the Icecat product photo into `AssetType.model_image` with strict host allowlist (`images.icecat.biz`), redirect blocking, MIME check, and size limit (Asset Types only).
- **Read-Only REST API:** exposes linked records at `/api/plugins/itambox_plugin_icecat/links/`.

## Configuration

Activate the plugin and provide your own Open Icecat or Full Icecat account credentials:

```bash
ITAMBOX_PLUGINS=itambox_plugin_icecat
ITAMBOX_PLUGINS_CONFIG='{"itambox_plugin_icecat":{"username":"your-icecat-user","language":"en","download_images":true}}'
ITAMBOX_PLUGIN_ITAMBOX_PLUGIN_ICECAT_APP_KEY="optional-app-key"
```

| Setting | Type | Default | Notes |
| --- | --- | --- | --- |
| `username` | `str` | *(required)* | Open Icecat or Full Icecat account username |
| `app_key` | `str` | `""` | Optional secret app key (`secret=True`) |
| `language` | `str` | `"en"` | Preferred Icecat response language (`en`, `de`, …) |
| `download_images` | `bool` | `true` | Download product images locally to `model_image` |
| `timeout_seconds` | `int` | `10` | HTTP timeout for Icecat API and image requests |

## Attribution

Product data retrieved from Open Icecat is governed by the Icecat Open Content License (OPL). Lookup previews and detail panels display Icecat attribution.

## Security

Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## License

Apache-2.0, see [LICENSE](LICENSE).
