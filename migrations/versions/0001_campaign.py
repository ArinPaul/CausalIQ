"""Create versioned binary campaign snapshots."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    """Enforce dataset identity, unit grain and binary assignment in PostgreSQL."""
    op.create_table(
        "dataset_versions",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("row_count", sa.Integer, nullable=False),
        sa.CheckConstraint("row_count > 0", name="positive_row_count"),
    )
    op.create_table(
        "campaign_units",
        sa.Column(
            "digest", sa.String(64), sa.ForeignKey("dataset_versions.digest"), primary_key=True
        ),
        sa.Column("customer_id", sa.Text, primary_key=True),
        sa.Column("assignment", sa.SmallInteger, nullable=False),
        sa.Column("converted", sa.Boolean, nullable=False),
        sa.CheckConstraint("assignment IN (0, 1)", name="binary_assignment"),
        sa.CheckConstraint("btrim(customer_id) <> ''", name="nonempty_customer_id"),
    )


def downgrade() -> None:
    """Remove dependent units before dataset metadata."""
    op.drop_table("campaign_units")
    op.drop_table("dataset_versions")
