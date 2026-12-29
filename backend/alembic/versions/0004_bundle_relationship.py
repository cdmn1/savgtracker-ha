"""Add Bundle as a collection-entry relationship kind."""

from alembic import op

revision = "0004_bundle_relationship"
down_revision = "0003_item_condition_artwork"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL enum values are additive. IF NOT EXISTS makes this safe if
    # the value was introduced manually before the migration is applied.
    op.execute("ALTER TYPE relationship_kind ADD VALUE IF NOT EXISTS 'bundle'")


def downgrade() -> None:
    # PostgreSQL does not support removing an enum value in-place. Keeping the
    # value is non-destructive and avoids rewriting existing relationship data.
    pass
