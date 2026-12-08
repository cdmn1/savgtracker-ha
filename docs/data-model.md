# SAVGTracker — data model

This document describes the intent behind `database/migrations/0001_initial.sql`.

## Entity overview

| Entity | Purpose |
|---|---|
| `systems` | Editable platform/system hierarchy; regional children are independent scopes |
| `regions` | Editable region taxonomy (PAL, NTSC-J, NTSC-U, etc.) |
| `media_formats` | Editable physical/digital media taxonomy |
| `item_types` | Hierarchical main type and subtype taxonomy (Software, Hardware, Console, Peripheral, etc.) |
| `catalogue_releases` | Checklist/catalogue records, independent of ownership |
| `catalogue_release_media` | Media formats associated with a catalogue release |
| `collection_entries` | One row per physical copy or hardware item |
| `entry_media_formats` | Media formats associated with an individual collection entry |
| `entry_contents` | Copy-specific Yes/No/N/A contents and optional descriptions |
| `entry_assets` | Artwork and other source-linked asset metadata, including a persistent local cached filename |
| `source_providers` | Known external catalogue provider definitions |
| `entry_source_records` | Source URLs and provider identifiers attached to entries |
| `audit_events` | Append-only audit history; last audit is also cached on the entry |
| `app_settings` | Small set of application-wide preferences |

## Collection entry identity and relationships

Every `collection_entries` row has a permanent UUID primary key and a unique positive `entry_number`. The item number is user-editable and is independent of the UUID. New entries suggest the lowest available positive number; gaps are reused, deletion frees a number, and no existing item is renumbered automatically. The database enforces uniqueness and positivity. Each row represents one physical copy.

`related_entry_id` and `relationship_kind` are both null for an independent entry. For a linked entry, `related_entry_id` points directly to its main entry and `relationship_kind` is `duplicate` or `variant`. Links are intentionally one-level: a linked child cannot itself be a parent. The database enforces this with a trigger.

A main entry can have many linked children. The database blocks deletion of a main entry while children still reference it. Reassign or detach children first.

A duplicate means another copy of the same release. A variant means a meaningful physical difference such as artwork, packaging, language, stickers or inserts. Product code and barcode are non-unique searchable metadata.

## Names and Unicode

- `display_name`: canonical title or a specific variant label; default list title.
- `friendly_name`: optional alias, searchable alongside `display_name`.
- The collection display preference is stored in `app_settings` and supports `display`, `friendly` or `both`.

PostgreSQL UTF-8 supports Japanese, accented European languages and other Unicode names.

## Taxonomy

Systems support a parent reference and optional region association. Parent-child cycles are rejected. Child systems remain distinct checklist and ownership scopes.

Item types support a parent reference, allowing Software/Hardware main categories and subtypes such as Cartridge, CD, Console, Peripheral — Controller, Peripheral — Memory Card, Light Gun, Steering Wheel, Adapter and Other.

Media format is independent of item type. For example, Bundle is a software subtype; the physical contents of the bundle are recorded separately.

All taxonomies support stable IDs, ordering and deactivation. Renaming a taxonomy row does not break associations. A taxonomy row in use should be deactivated rather than deleted.

## Copy contents

The eight initial component keys are:

- `box`
- `manual`
- `manual_pt`
- `obi`
- `media`
- `sleeve`
- `registration_card`
- `flyer_catalog`

Each row has status `yes`, `no` or `na`. Registration Card and Flyer/Catalog can carry a description when Yes. If a status changes away from Yes, retain the description in storage but hide it in the view. View screens omit N/A rows. N/A is excluded from completeness calculations.

## Purchase and personal metadata

`condition` is an optional per-copy value: Sealed, Mint, Very good, Good, Reasonable, Poor or Terrible. It is not shared across duplicate/variant relationships and audits never change it.

Purchase amount uses `NUMERIC(12,2)`; currency is an ISO 4217 code. Vendor remains free text, with suggestions derived from previously entered values rather than a mandatory vendor registry. Vendor comments and item comments are separate.

Audit history is append-only. `last_audited_at` on the entry supports fast filtering; audit events provide history.

## PriceCharting

`pricecharting_status` is `yes`, `no` or `na`. The URL is optional and is displayed only when status is Yes. Changing status must not erase the stored URL. No prices or valuations are stored.

## Catalogue completeness

A `catalogue_release` can exist without an owned copy. A physical entry can exist without a catalogue match. The optional link from entry to catalogue release allows the UI to calculate owned/missing checklist state within each system/region.

Parent system statistics aggregate child systems for display, but matching/ownership remains scoped to the specific child. The application must not infer ownership of a Japanese release from a PAL copy.

## Indexing and integrity

The migration includes indexes for names, system/region filtering, source lookup, related entries, barcode/product-code lookup and checklist queries. Barcode and product code are deliberately non-unique.
