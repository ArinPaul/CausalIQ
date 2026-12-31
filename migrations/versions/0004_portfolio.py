"""Expose only curated public summaries to the application login."""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    """No login password exists until local provisioning."""
    op.execute("CREATE ROLE causaliq_reader LOGIN")
    op.execute("""CREATE TABLE portfolio_runs (
        slug text PRIMARY KEY,
        status text NOT NULL CHECK (status IN ('complete','failed')),
        evidence jsonb NOT NULL
    )""")
    op.execute("""CREATE VIEW published_runs WITH (security_barrier=true) AS
        SELECT slug,evidence FROM portfolio_runs WHERE status='complete'""")
    op.execute("GRANT SELECT ON published_runs TO causaliq_reader")


def downgrade() -> None:
    """Remove the curated snapshot while retaining the original benchmark records."""
    op.execute("DROP VIEW published_runs")
    op.execute("DROP TABLE portfolio_runs")
    op.execute("DROP ROLE causaliq_reader")
