"""Allow editable item numbers, add physical condition and local artwork path."""

import sqlalchemy as sa

from alembic import op

revision = "0003_item_numbers_condition_artwork"
down_revision = "0002_enable_vgcollect"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE collection_entries ALTER COLUMN entry_number DROP IDENTITY IF EXISTS")
    op.create_check_constraint(
        "collection_entries_entry_number_positive",
        "collection_entries",
        "entry_number > 0",
    )
    op.add_column("collection_entries", sa.Column("condition", sa.String(length=20), nullable=True))
    op.create_check_constraint(
        "collection_entries_condition_check",
        "collection_entries",
        ("condition IS NULL OR condition IN ('Sealed', 'Mint', 'Very good', 'Good', "
         "'Reasonable', 'Poor', 'Terrible')"),
    )
    op.add_column("entry_assets", sa.Column("local_path", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("entry_assets", "local_path")
    op.drop_constraint(
        "collection_entries_entry_number_positive",
        "collection_entries",
        type_="check",
    )
    op.drop_constraint("collection_entries_condition_check", "collection_entries", type_="check")
    op.drop_column("collection_entries", "condition")
    # Identity is intentionally not reinstated: doing so could conflict with
    # manually assigned values. A downgrade must never rewrite item numbers.
