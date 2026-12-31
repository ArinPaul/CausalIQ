"""Track benchmark attempts and their local MLflow references."""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    """Keep authoritative summaries with their content and execution identifiers."""
    op.execute("""
        CREATE TABLE benchmark_runs (
            run_id uuid PRIMARY KEY,
            study text NOT NULL,
            started_at timestamptz NOT NULL DEFAULT now(),
            finished_at timestamptz,
            status text NOT NULL
                CHECK (status IN ('running','complete','failed','tracking_failed')),
            mlflow_id text UNIQUE,
            manifest jsonb NOT NULL,
            digest text,
            summary jsonb,
            resources jsonb,
            error text
        )
    """)


def downgrade() -> None:
    """Remove only benchmark metadata."""
    op.drop_table("benchmark_runs")
