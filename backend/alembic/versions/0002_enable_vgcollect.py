"""Enable user-initiated VGCollect public item-page imports."""

from alembic import op

revision = "0002_enable_vgcollect"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE source_providers
        SET is_enabled = TRUE
        WHERE code = 'vgcollect'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE source_providers
        SET is_enabled = FALSE
        WHERE code = 'vgcollect'
        """
    )
