import sqlalchemy as sa
from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.create_table(
        "research_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "research_id",
            sa.String(36),
            sa.ForeignKey("research.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("observed", sa.Date, nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("detail", sa.JSON, nullable=False),
    )
    op.create_index(
        "ix_evidence_history", "research_evidence", ["research_id", "kind", "observed"]
    )


def downgrade():
    op.drop_table("research_evidence")
