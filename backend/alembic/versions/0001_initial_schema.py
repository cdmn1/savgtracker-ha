"""Create the initial SAVG Tracker schema from the canonical SQL migration."""

from pathlib import Path

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Keep the SQL file as the canonical schema definition. Alembic owns the
    # migration history; the SQL itself is executed inside Alembic's transaction.
    schema_path = (
        Path(__file__).resolve().parents[3]
        / "database"
        / "migrations"
        / "0001_initial.sql"
    )
    sql = schema_path.read_text(encoding="utf-8")
    op.execute(sql)


def downgrade() -> None:
    raise RuntimeError(
        "The initial schema contains user-data tables and is intentionally not "
        "reversible. Restore a backup or create a forward migration instead."
    )
