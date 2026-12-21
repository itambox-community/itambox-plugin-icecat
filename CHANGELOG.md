# Changelog

All notable changes to this project are recorded here.

## 0.2.0 - 2026-12-21

- Update `itambox_range` to `>=1.1,<1.3` for the ITAMbox 1.1 / 1.2 release lines.
- Migrate `ReferenceEntry` from `TenantScopingManager` to `ExplicitScopeManager` and scope the GraphQL query explicitly via `.for_scope(Scope.current())`.
- Add migration `0002_referenceentry_notes` (`notes` field) so upgrade/rollback qualification exercises plugin migrations end to end.
- Update CI host pin to ITAMbox `v1.1.2` (`4da3cd90`) and `uv` `0.13.15`.

## 0.1.0 - 2026-12-21

- Add the installable reference plugin package and its initial compatibility manifest.
- Exercise the tenant-scoped model, template panel, shared navigation item, plugin UI, read-only REST API, GraphQL query, role permission target, schema-validated settings, and namespaced static/template assets.
- Add PostgreSQL-backed plugin integration tests and host template/CSP checks.
- Add host-helper CI and tag-driven GitHub Release / maintainer-triggered PyPI Trusted Publishing workflows.
- No package has been published to PyPI yet.
