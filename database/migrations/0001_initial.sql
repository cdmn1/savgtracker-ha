-- SAVGTracker initial schema
-- PostgreSQL 16+ (target runtime: PostgreSQL 18).
-- Apply through a migration runner; do not run against an existing populated
-- database without first checking migration state and taking a backup.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TYPE content_status AS ENUM ('yes', 'no', 'na');
CREATE TYPE relationship_kind AS ENUM ('duplicate', 'variant');
CREATE TYPE tracker_status AS ENUM ('yes', 'no', 'na');
CREATE TYPE source_record_kind AS ENUM ('catalogue', 'collection_import', 'reference');

CREATE TABLE regions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code            VARCHAR(32) NOT NULL UNIQUE,
    name            VARCHAR(100) NOT NULL,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE systems (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parent_id       UUID NULL REFERENCES systems(id) ON DELETE RESTRICT,
    region_id       UUID NULL REFERENCES regions(id) ON DELETE RESTRICT,
    code            VARCHAR(80) NULL,
    name            VARCHAR(160) NOT NULL,
    description     TEXT NULL,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX uq_systems_parent_code
    ON systems(parent_id, code) WHERE code IS NOT NULL;

CREATE INDEX idx_systems_parent_sort ON systems(parent_id, sort_order, name);
CREATE INDEX idx_systems_region ON systems(region_id);

INSERT INTO regions(code, name, sort_order) VALUES
    ('PAL', 'PAL', 10),
    ('NTSC-J', 'NTSC-J', 20),
    ('NTSC-U', 'NTSC-U', 30),
    ('WORLD', 'World', 40),
    ('OTHER', 'Other / Unknown', 90);

CREATE TABLE media_formats (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code            VARCHAR(60) NOT NULL UNIQUE,
    name            VARCHAR(100) NOT NULL,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO media_formats(code, name, sort_order) VALUES
    ('CD', 'CD', 10),
    ('DVD', 'DVD', 20),
    ('BLURAY', 'Blu-ray', 30),
    ('CARTRIDGE', 'Cartridge', 40),
    ('FLOPPY', 'Floppy Disk', 50),
    ('CASSETTE', 'Cassette', 60),
    ('DIGITAL', 'Digital', 70),
    ('OTHER', 'Other', 90);

CREATE TABLE item_types (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parent_id       UUID NULL REFERENCES item_types(id) ON DELETE RESTRICT,
    code            VARCHAR(60) NOT NULL,
    name            VARCHAR(100) NOT NULL,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT item_types_parent_code_unique UNIQUE NULLS NOT DISTINCT (parent_id, code)
);

CREATE INDEX idx_item_types_parent_sort ON item_types(parent_id, sort_order, name);

INSERT INTO item_types(id, parent_id, code, name, sort_order) VALUES
    ('10000000-0000-4000-8000-000000000001', NULL, 'SOFTWARE', 'Software', 10),
    ('10000000-0000-4000-8000-000000000002', NULL, 'HARDWARE', 'Hardware', 20);

INSERT INTO item_types(parent_id, code, name, sort_order)
SELECT root.id, child.code, child.name, child.sort_order
FROM item_types root
CROSS JOIN (VALUES
    ('SOFTWARE', 'BUNDLE', 'Bundle', 10),
    ('SOFTWARE', 'OTHER', 'Other', 90),
    ('HARDWARE', 'CONSOLE', 'Console', 10),
    ('HARDWARE', 'ARCADE_BOARD', 'Arcade Board', 20),
    ('HARDWARE', 'PERIPHERAL_CONTROLLER', 'Peripheral — Controller', 30),
    ('HARDWARE', 'PERIPHERAL_MEMORY_CARD', 'Peripheral — Memory Card', 40),
    ('HARDWARE', 'PERIPHERAL_LIGHT_GUN', 'Peripheral — Light Gun', 50),
    ('HARDWARE', 'PERIPHERAL_STEERING_WHEEL', 'Peripheral — Steering Wheel', 60),
    ('HARDWARE', 'PERIPHERAL_ADAPTER', 'Peripheral — Adapter', 70),
    ('HARDWARE', 'PERIPHERAL_OTHER', 'Peripheral — Other', 80),
    ('HARDWARE', 'ACCESSORY', 'Accessory', 90),
    ('HARDWARE', 'OTHER', 'Other', 100)
) AS child(parent_code, code, name, sort_order)
WHERE root.code = child.parent_code AND root.parent_id IS NULL;

CREATE TABLE source_providers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code            VARCHAR(60) NOT NULL UNIQUE,
    name            VARCHAR(120) NOT NULL,
    base_url        TEXT NULL,
    is_enabled      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE catalogue_releases (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    system_id           UUID NOT NULL REFERENCES systems(id) ON DELETE RESTRICT,
    region_id           UUID NULL REFERENCES regions(id) ON DELETE RESTRICT,
    display_name        TEXT NOT NULL,
    friendly_name       TEXT NULL,
    release_type        VARCHAR(100) NULL,
    product_code        VARCHAR(120) NULL,
    barcode             VARCHAR(80) NULL,
    release_year        SMALLINT NULL CHECK (release_year IS NULL OR release_year BETWEEN 1950 AND 2200),
    release_date        DATE NULL,
    publisher           TEXT NULL,
    developer           TEXT NULL,
    genre               TEXT NULL,
    description         TEXT NULL,
    source_provider_id  UUID NULL REFERENCES source_providers(id) ON DELETE SET NULL,
    source_url          TEXT NULL,
    source_record_key   TEXT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_catalogue_system_region ON catalogue_releases(system_id, region_id);
CREATE INDEX idx_catalogue_display_name ON catalogue_releases USING GIN (to_tsvector('simple', display_name));
CREATE INDEX idx_catalogue_friendly_name ON catalogue_releases USING GIN (to_tsvector('simple', coalesce(friendly_name, '')));
CREATE INDEX idx_catalogue_product_code ON catalogue_releases(product_code);
CREATE INDEX idx_catalogue_barcode ON catalogue_releases(barcode);
CREATE UNIQUE INDEX uq_catalogue_source_record
    ON catalogue_releases(source_provider_id, source_record_key)
    WHERE source_provider_id IS NOT NULL AND source_record_key IS NOT NULL;

CREATE TABLE catalogue_release_media (
    catalogue_release_id UUID NOT NULL REFERENCES catalogue_releases(id) ON DELETE CASCADE,
    media_format_id      UUID NOT NULL REFERENCES media_formats(id) ON DELETE RESTRICT,
    PRIMARY KEY (catalogue_release_id, media_format_id)
);

CREATE TABLE collection_entries (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entry_number            BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
    display_name            TEXT NOT NULL,
    friendly_name           TEXT NULL,
    item_type_id            UUID NOT NULL REFERENCES item_types(id) ON DELETE RESTRICT,
    system_id               UUID NULL REFERENCES systems(id) ON DELETE RESTRICT,
    region_id               UUID NULL REFERENCES regions(id) ON DELETE RESTRICT,
    catalogue_release_id    UUID NULL REFERENCES catalogue_releases(id) ON DELETE SET NULL,
    related_entry_id        UUID NULL REFERENCES collection_entries(id) ON DELETE RESTRICT,
    relationship_kind       relationship_kind NULL,
    product_code            VARCHAR(120) NULL,
    barcode                 VARCHAR(80) NULL,
    release_year            SMALLINT NULL CHECK (release_year IS NULL OR release_year BETWEEN 1950 AND 2200),
    publisher               TEXT NULL,
    developer               TEXT NULL,
    genre                   TEXT NULL,
    description             TEXT NULL,
    condition_notes         TEXT NULL,
    purchase_price          NUMERIC(12,2) NULL CHECK (purchase_price IS NULL OR purchase_price >= 0),
    purchase_currency       CHAR(3) NULL,
    purchase_date           DATE NULL,
    vendor                  TEXT NULL,
    vendor_comments         TEXT NULL,
    comments                TEXT NULL,
    last_audited_at         DATE NULL,
    pricecharting_status    tracker_status NOT NULL DEFAULT 'na',
    pricecharting_url       TEXT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT entry_relationship_pair CHECK (
        (related_entry_id IS NULL AND relationship_kind IS NULL)
        OR (related_entry_id IS NOT NULL AND relationship_kind IS NOT NULL)
    ),
    CONSTRAINT entry_not_related_to_self CHECK (related_entry_id IS NULL OR related_entry_id <> id),
    CONSTRAINT entry_currency_format CHECK (
        purchase_currency IS NULL OR purchase_currency ~ '^[A-Z]{3}$'
    )
);

CREATE INDEX idx_entries_display_name ON collection_entries USING GIN (to_tsvector('simple', display_name));
CREATE INDEX idx_entries_friendly_name ON collection_entries USING GIN (to_tsvector('simple', coalesce(friendly_name, '')));
CREATE INDEX idx_entries_system_region ON collection_entries(system_id, region_id);
CREATE INDEX idx_entries_type ON collection_entries(item_type_id);
CREATE INDEX idx_entries_related ON collection_entries(related_entry_id);
CREATE INDEX idx_entries_catalogue_release ON collection_entries(catalogue_release_id);
CREATE INDEX idx_entries_barcode ON collection_entries(barcode);
CREATE INDEX idx_entries_product_code ON collection_entries(product_code);
CREATE INDEX idx_entries_pricecharting ON collection_entries(pricecharting_status);
CREATE INDEX idx_entries_last_audit ON collection_entries(last_audited_at);

CREATE TABLE entry_media_formats (
    collection_entry_id UUID NOT NULL REFERENCES collection_entries(id) ON DELETE CASCADE,
    media_format_id     UUID NOT NULL REFERENCES media_formats(id) ON DELETE RESTRICT,
    PRIMARY KEY (collection_entry_id, media_format_id)
);

CREATE TABLE entry_contents (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    collection_entry_id UUID NOT NULL REFERENCES collection_entries(id) ON DELETE CASCADE,
    component_key       VARCHAR(40) NOT NULL CHECK (component_key IN (
        'box', 'manual', 'manual_pt', 'obi', 'media', 'sleeve',
        'registration_card', 'flyer_catalog'
    )),
    status              content_status NOT NULL DEFAULT 'na',
    description         TEXT NULL,
    sort_order          SMALLINT NOT NULL DEFAULT 0,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT entry_contents_component_unique UNIQUE (collection_entry_id, component_key)
);

CREATE INDEX idx_entry_contents_status ON entry_contents(component_key, status);

-- Every new collection item starts with all eight physical-content fields set
-- to N/A. The UI can then update individual fields without missing-row logic.
CREATE FUNCTION seed_entry_contents() RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO entry_contents(collection_entry_id, component_key, status, sort_order)
    VALUES
        (NEW.id, 'box', 'na', 10),
        (NEW.id, 'manual', 'na', 20),
        (NEW.id, 'manual_pt', 'na', 30),
        (NEW.id, 'obi', 'na', 40),
        (NEW.id, 'media', 'na', 50),
        (NEW.id, 'sleeve', 'na', 60),
        (NEW.id, 'registration_card', 'na', 70),
        (NEW.id, 'flyer_catalog', 'na', 80);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER collection_entry_seed_contents
    AFTER INSERT ON collection_entries
    FOR EACH ROW EXECUTE FUNCTION seed_entry_contents();

CREATE TABLE entry_assets (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    collection_entry_id UUID NOT NULL REFERENCES collection_entries(id) ON DELETE CASCADE,
    asset_kind          VARCHAR(40) NOT NULL,
    url                 TEXT NOT NULL,
    alt_text            TEXT NULL,
    source_provider_id  UUID NULL REFERENCES source_providers(id) ON DELETE SET NULL,
    sort_order          INTEGER NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE entry_source_records (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    collection_entry_id UUID NOT NULL REFERENCES collection_entries(id) ON DELETE CASCADE,
    source_provider_id  UUID NOT NULL REFERENCES source_providers(id) ON DELETE RESTRICT,
    record_kind         source_record_kind NOT NULL DEFAULT 'reference',
    source_url          TEXT NOT NULL,
    source_record_key   TEXT NULL,
    imported_at         TIMESTAMPTZ NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT entry_source_url_unique UNIQUE (collection_entry_id, source_provider_id, source_url)
);

CREATE INDEX idx_entry_source_key ON entry_source_records(source_provider_id, source_record_key);

CREATE TABLE audit_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    collection_entry_id UUID NOT NULL REFERENCES collection_entries(id) ON DELETE CASCADE,
    audited_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    notes               TEXT NULL
);

CREATE INDEX idx_audit_events_entry_date ON audit_events(collection_entry_id, audited_at DESC);

CREATE TABLE app_settings (
    key             VARCHAR(100) PRIMARY KEY,
    value           JSONB NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO app_settings(key, value) VALUES
    ('collection_name_display', '"display"'),
    ('default_currency', '"EUR"');

-- Reject system and type hierarchy cycles.
CREATE FUNCTION prevent_taxonomy_cycle() RETURNS TRIGGER AS $$
DECLARE
    ancestor_id UUID;
BEGIN
    IF NEW.parent_id IS NULL THEN
        RETURN NEW;
    END IF;

    ancestor_id := NEW.parent_id;
    WHILE ancestor_id IS NOT NULL LOOP
        IF ancestor_id = NEW.id THEN
            RAISE EXCEPTION 'Hierarchy cycle is not allowed';
        END IF;

        IF TG_TABLE_NAME = 'systems' THEN
            SELECT parent_id INTO ancestor_id FROM systems WHERE id = ancestor_id;
        ELSE
            SELECT parent_id INTO ancestor_id FROM item_types WHERE id = ancestor_id;
        END IF;
    END LOOP;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER systems_prevent_cycle
    BEFORE INSERT OR UPDATE OF parent_id ON systems
    FOR EACH ROW EXECUTE FUNCTION prevent_taxonomy_cycle();

CREATE TRIGGER item_types_prevent_cycle
    BEFORE INSERT OR UPDATE OF parent_id ON item_types
    FOR EACH ROW EXECUTE FUNCTION prevent_taxonomy_cycle();

-- Linked copies must point directly to a main entry, never to another child.
CREATE FUNCTION enforce_entry_relationship_root() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.related_entry_id IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM collection_entries WHERE related_entry_id = NEW.id) THEN
            RAISE EXCEPTION 'An entry with related children cannot become a child entry';
        END IF;
        IF EXISTS (
            SELECT 1 FROM collection_entries
            WHERE id = NEW.related_entry_id AND related_entry_id IS NOT NULL
        ) THEN
            RAISE EXCEPTION 'A related entry must point directly to a main entry';
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER entry_relationship_root
    BEFORE INSERT OR UPDATE OF related_entry_id ON collection_entries
    FOR EACH ROW EXECUTE FUNCTION enforce_entry_relationship_root();

-- Prevent deleting a main entry while linked copies still refer to it.
CREATE FUNCTION prevent_main_entry_delete() RETURNS TRIGGER AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM collection_entries WHERE related_entry_id = OLD.id) THEN
        RAISE EXCEPTION 'Reassign or detach related entries before deleting this entry';
    END IF;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER entry_delete_guard
    BEFORE DELETE ON collection_entries
    FOR EACH ROW EXECUTE FUNCTION prevent_main_entry_delete();

-- Initial provider registry. Retrieval must remain disabled until policy/terms
-- have been reviewed and the provider adapter is explicitly enabled.
INSERT INTO source_providers(code, name, base_url, is_enabled) VALUES
    ('vgcollect', 'VGCollect', 'https://vgcollect.com', FALSE);

COMMIT;
