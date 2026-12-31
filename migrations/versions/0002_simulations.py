"""Keep synthetic campaign snapshots behind a development-only view."""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    """Only the runner needs the full cohort and replay metadata."""
    op.execute("""
        CREATE TABLE simulation_runs (
            run_id text PRIMARY KEY,
            manifest jsonb NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE simulation_units (
            run_id text REFERENCES simulation_runs NOT NULL,
            customer_id text NOT NULL,
            split text NOT NULL CHECK (split IN ('train', 'validation', 'final')),
            x double precision NOT NULL,
            z smallint NOT NULL CHECK (z IN (0,1)),
            assignment smallint NOT NULL CHECK (assignment IN (0,1)),
            converted boolean NOT NULL,
            PRIMARY KEY (run_id, customer_id)
        )
    """)
    op.execute("CREATE ROLE causaliq_development NOLOGIN")
    op.execute("""
        CREATE VIEW development_units WITH (security_barrier=true) AS
        SELECT run_id, customer_id, split, x, z, assignment, converted
        FROM simulation_units WHERE split IN ('train', 'validation')
    """)
    op.execute("GRANT SELECT ON development_units TO causaliq_development")


def downgrade() -> None:
    """Drop only the simulation layer."""
    op.execute("DROP VIEW development_units")
    op.execute("DROP ROLE causaliq_development")
    op.execute("DROP TABLE simulation_units")
    op.execute("DROP TABLE simulation_runs")
