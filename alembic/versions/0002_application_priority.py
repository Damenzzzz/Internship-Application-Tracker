import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "applications",
        sa.Column("priority", sa.String(length=10), server_default="Target", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_applications_priority"),
        "applications",
        "priority IN ('Dream', 'Target', 'Backup')",
    )


def downgrade():
    op.drop_constraint(op.f("ck_applications_priority"), "applications", type_="check")
    op.drop_column("applications", "priority")
