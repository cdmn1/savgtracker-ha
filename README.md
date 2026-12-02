# SAVGTracker

A self-hosted collection manager for physical video games, consoles, hardware and peripherals.

SAVGTracker is designed for collectors who need accurate release-level and copy-level records, especially across PAL, Japanese and other regional catalogues. It is not a playthrough tracker or a valuation/marketplace application.

## Project status

**Foundation phase — architecture and initial database model.**

The first milestone establishes the domain model and persistence architecture before implementing collection workflows or external catalogue adapters.

## Core principles

- Every physical copy is an independent collection entry with a stable, unique ID.
- Duplicate and variant relationships are optional, user-confirmed links. They never merge or overwrite records.
- Main display names and friendly/search names are separate fields, with Unicode support throughout.
- Systems can be grouped into editable parent/child families, while regional child systems remain independently ownable.
- Catalogue checklist coverage, physical-copy completeness and PriceCharting tracking coverage are separate concepts.
- Hardware, consoles, peripherals and accessories belong in the same collection.
- Personal purchase, condition, audit and contents data belongs to each physical copy.
- External catalogue imports are previewed and confirmed before saving; external data never silently overwrites personal data.
- No game valuations, selling workflow or playtime tracking.

## Initial technical direction

- PostgreSQL relational database
- Python application backend, using FastAPI and SQLAlchemy
- Alembic-managed schema migrations
- Modular monolith, with catalogue providers isolated behind adapters
- Container-first deployment, with a Home Assistant add-on as a supported deployment target
- AMD64 as the initial supported Home Assistant architecture

See [Architecture](docs/architecture.md) and [Data model](docs/data-model.md).

## Development

The initial SQL schema is in `database/migrations/0001_initial.sql`. It is the canonical starting point for the relational model; subsequent changes should be additive migrations and must preserve user data.

No production application or Home Assistant add-on image is published yet.
