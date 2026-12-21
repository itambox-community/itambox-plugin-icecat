# itambox-plugin-icecat

ITAMbox community plugin for looking up, creating, and enriching hardware **Asset Types** from the [Icecat](https://icecat.biz/) JSON API (Open Icecat free tier and Full Icecat).

## Features

- **Stateful product links (`IcecatProductLink`):** tracks `icecat_id`, match source (`ean`, `mpn`, `icecat_id`), language, payload checksum, mapped specification keys, and sync status per `AssetType`.
- **Lookup & Preview UI (`/plugins/icecat/`):** look up hardware models by **EAN/GTIN** or **Brand + Part Number (MPN)**, review mapped core specifications and product image before saving.
- **Asset Type Detail Integration:** adds an **Icecat Sync** panel and **Sync from Icecat** action to `assets.assettype` detail views for one-click re-sync / enrichment (non-destructive by default: fills empty fields unless overwrite is opted in).
- **Safe Image Downloads:** optional download of the Icecat product photo into `AssetType.model_image` with strict host allowlist (`images.icecat.biz`), redirect blocking, MIME check, and size limit.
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

## License

Apache-2.0, see [LICENSE](LICENSE).
