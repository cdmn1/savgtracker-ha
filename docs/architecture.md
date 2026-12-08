# SAVGTracker — initial architecture

## 1. Product boundary

SAVGTracker is a private, self-hosted inventory and catalogue checklist for physical video-game collections and related hardware.

It answers three different questions without conflating them:

1. **Catalogue coverage:** Which known releases in a selected system/region checklist are owned or missing?
2. **Physical completeness:** What is present in each individual copy (box, manual, media, inserts, etc.)?
3. **External tracker coverage:** Which owned entries have a PriceCharting reference recorded?

The application does not track playthroughs, hours played, market prices, valuations, buying/selling or lending in the initial scope.

## 2. Application shape

Use a **modular monolith** initially. The domain is relational and consistency-sensitive; splitting it into services would add operational complexity without a current benefit.

Proposed runtime:

- **Web/API:** FastAPI application.
- **Persistence:** SQLAlchemy 2.x with PostgreSQL.
- **Migrations:** Alembic. The SQL migration in `database/migrations` documents the initial target schema.
- **UI:** Server-rendered HTML with progressive enhancement (HTMX or equivalent). This avoids a separate frontend build/runtime for the first release while keeping interactions responsive.
- **Background work:** VGCollect import and refresh are bounded single-page requests. A lightweight in-process scheduler creates database backups at the configured interval; it does not crawl external catalogues.
- **Packaging:** Docker image and Compose for development; Home Assistant add-on packaging as a deployment layer, not a separate application implementation.

Keep the application independent of Home Assistant. HA-specific configuration, ingress, persistence mounts, health checks and lifecycle integration belong in a thin packaging layer.

## 3. Logical modules

| Module | Responsibility |
|---|---|
| Collection | Physical entries, copy-specific data, duplicate/variant relationships |
| Taxonomy | Systems, regions, media formats, item types and subtypes |
| Catalogue | Release records and per-system/region checklist |
| Completeness | Copy contents and calculated physical-completeness statistics |
| Acquisition | Purchase date, paid amount, currency, vendor and vendor notes |
| Audit | Last-audited date and audit status |
| Sources | External provider identity, source URLs and imported metadata |
| Import | One-page URL intake, provider adapters, preview and explicit confirmation |
| Dashboard | Separate catalogue, physical-completeness and external-tracker statistics |
| Settings | Display-name preference, currencies and user-editable taxonomy |

Modules share one database and one deployment. Module boundaries should be reflected in Python packages and service/repository interfaces.

## 4. Data ownership and update rules

### User-owned data

The following are always user-owned and must not be overwritten by an importer:

- Friendly name
- Duplicate/variant relationship
- Condition, purchase amount, currency, date and vendor
- Vendor comments and item comments
- Physical contents statuses and descriptions
- PriceCharting tracking status and URL
- Last audit date
- User-selected system, region and type, unless the user explicitly accepts a proposed change

### Imported catalogue data

Imported title, platform, region, release identifiers, publisher, developer, release date, genre, artwork and provider URL are catalogue metadata. Every import must be previewed. Conflicting existing values require an explicit choice.

A provider adapter must not be able to write directly to personal-copy fields.

## 5. Collection identity

A `collection_entry` represents one physical object/copy, not an abstract game and not a release shared by multiple copies.

- Each entry receives a permanent UUID and a collection-wide unique positive item number. The lowest free positive number is suggested for new entries; users may assign or edit numbers, gaps are allowed, and existing records are never renumbered automatically.
- Two copies of the same edition are two rows with independent contents, condition notes, purchase details and audit dates.
- A nullable self-reference links a child entry to a user-selected main entry.
- Relationship kind is either `duplicate` or `variant`. No relationship means independent.
- Barcode and product code are searchable hints only. They are deliberately not unique constraints.
- Variants may share barcodes/product codes; those identifiers never determine relationship kind.
- Deleting a main entry with linked children must be blocked until children are reassigned or made independent.

## 6. Systems and regional identity

Systems are hierarchical taxonomy records. A parent can group regional children, for example:

- Sega Mega-CD
  - Sega Mega-CD [EU]
  - Sega CD [US]
  - Sega Mega-CD [JPN]

A child system remains a distinct ownership/checklist scope. Parent views may aggregate child statistics, but ownership in one child must never imply ownership in another. The hierarchy must prevent cycles.

## 7. Catalogue and checklist model

Catalogue releases are distinct from physical copies. A release can be listed in a system/region checklist whether or not the user owns it.

A collection entry may optionally link to a catalogue release. Entries can also exist without any external catalogue match. Checklist entries can be manually created to cover obscure or regional releases missing from providers.

Provider adapters are isolated and versionable. Initial URL import target: VGCollect, subject to confirming that the intended single-page retrieval and extraction comply with the provider's terms. The first implementation should only fetch a user-submitted page, show a preview, and wait for confirmation. No crawling, bulk scraping or background catalogue mirroring.

## 8. Security and operational requirements

- Bind database access to the application network; do not expose PostgreSQL publicly.
- Use parameterized ORM/database operations.
- URL import must enforce HTTPS, provider/domain allowlists, redirect revalidation, private/reserved IP blocking, response-size limits and timeouts to mitigate SSRF.
- Store secrets in environment/HA secret configuration, never in the repository.
- Backups and artwork are written to the writable app-specific Home Assistant configuration mount (`/config` in the container) and must not be exposed as a web directory. PostgreSQL custom-format dumps are compressed and wrapped in timestamped `.tar.gz` archives.
- Database schema changes must use migrations. Never recreate or reset the database as an upgrade strategy.
- Health checks should distinguish application readiness from database availability.
- Preserve user data across container replacement and add-on upgrades.

## 9. Deployment direction

Initial deployment targets:

1. Local Docker/Compose development.
2. Home Assistant add-on on AMD64.

The add-on will use persistent storage for PostgreSQL data and a separately configurable backup location. The application must not assume a fixed LAN address, fixed ingress token or a single cabinet/device.

## 10. Suggested implementation milestones

1. **Foundation:** repository structure, configuration, database connection, migrations, health endpoint.
2. **Taxonomy:** editable systems/regions/media/types manager with safe rename/deactivation and hierarchy validation.
3. **Collection CRUD:** add/edit/view physical entries, contents, purchase fields and relationships.
4. **Search and duplicate suggestions:** search both names and compare title/platform/region/product code/barcode without blocking creation.
5. **Catalogue checklists:** manual catalogue releases and ownership matching, regional filters and parent aggregation.
6. **URL intake:** provider adapter interface, single-page preview, explicit import confirmation.
7. **Dashboard and audits:** distinct coverage metrics, audit filters and one-click audit date.
8. **Home Assistant packaging:** AMD64 image, ingress, persistent data, local artwork cache, compressed scheduled backups and upgrade-safe migrations.

## 11. Architecture decisions

- **ADR-0001:** Modular monolith and PostgreSQL. Keep deployment simple and transactional.
- **ADR-0002:** A physical copy is the primary collection record. Do not force a game/release/copy hierarchy on users.
- **ADR-0003:** Optional user-confirmed duplicate/variant links. Never auto-merge.
- **ADR-0004:** Catalogue coverage, physical completeness and PriceCharting tracking are independent measures.
