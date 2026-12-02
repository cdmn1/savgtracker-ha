# Changelog

All notable user-facing changes to the SAVG Tracker Home Assistant app are recorded here, with the newest release first.

## [0.1.3] - 2026-12-02

### Changed
- Replaced the basic browser-default presentation with a cohesive dark collection-manager interface.
- Added a persistent navigation sidebar on desktop and compact navigation on smaller screens.
- Redesigned the dashboard with clearer collection statistics, catalogue checklist coverage and recent additions.
- Refreshed the collection browser, search/filter bar, table hierarchy, buttons, forms, panels and status indicators.
- Added responsive layouts for mobile and tablet widths while retaining the existing FastAPI/Jinja/HTMX architecture.

### Data and upgrade notes
- Presentation-only release; no database schema changes or data migrations.
- Existing collection data remains in the persistent `/data` directory.

## [0.1.2] - 2026-12-02

### Fixed
- Fixed stylesheet and JavaScript asset URL generation to use the Home Assistant Ingress root path explicitly.
- Added a release smoke-test check that confirms the built app serves its CSS stylesheet.

### Data and upgrade notes
- Existing collection data remains in the persistent `/data` directory. No database reset or data migration is required for this change.

## [0.1.1] - 2026-12-02

### Fixed
- Fixed Home Assistant Ingress client-IP detection. Uvicorn no longer rewrites the proxy client address before the app's Ingress access check, allowing legitimate Home Assistant Ingress requests to reach the interface.
- Kept the Ingress-only access restriction in place; this change does not expose a direct app port.

### Changed
- Bumped the Home Assistant app version so Supervisor can detect and offer the update.

### Data and upgrade notes
- Existing collection data is retained in the persistent `/data` directory. This release does not intentionally reset or replace the database.
- The app continues to use the bundled PostgreSQL database and automatic Alembic migrations at startup.

## [0.1.0] - 2026-12-02

### Added
- Initial AMD64 Home Assistant app packaging with Home Assistant Ingress.
- Bundled PostgreSQL 18 database, persisted under `/data`.
- Automatic database schema migration at startup.
- Europe/Lisbon default timezone, configurable through app options.
- Collection dashboard and server-rendered collection interface.
- Create, browse, view and edit individual physical collection entries.
- Per-copy contents checklist with Yes / No / N/A states, including Box, Manual, Manual PT, OBI, Media, Sleeve, Registration Card and Flyer/Catalog.
- Description fields for Registration Card and Flyer/Catalog when present.
- Per-copy PriceCharting tracking status and URL field; no valuation or pricing features.
- Optional user-managed duplicate and variant relationships between separate physical copies.
- Audit history and filters for items by audit recency.
- Taxonomy management for regions, systems, media formats and item types.
- Dashboard metrics separating physical-copy completeness, catalogue checklist coverage and PriceCharting tracking coverage.

### Notes
- Catalogue provider imports and configurable backup/restore workflows are still in development.
- The app is an early implementation focused on physical collection management, not playthrough tracking, playtime or market valuation.
