import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

WEBSITE_PATTERN = r"^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+([a-z]{2,63}|xn--[a-z0-9-]{1,59})$"


def upgrade():
    op.add_column(
        "applications",
        sa.Column("website", sa.String(length=253), server_default="", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_applications_website_host"),
        "applications",
        f"website = '' OR website ~ '{WEBSITE_PATTERN}'",
    )


def downgrade():
    op.drop_constraint(op.f("ck_applications_website_host"), "applications", type_="check")
    op.drop_column("applications", "website")
