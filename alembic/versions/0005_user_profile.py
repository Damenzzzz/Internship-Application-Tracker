import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TEXT_COLUMNS = ("full_name", "university", "major", "target_role")


def upgrade():
    for name in TEXT_COLUMNS:
        op.add_column("users", sa.Column(name, sa.String(length=120), server_default="", nullable=False))
    op.add_column("users", sa.Column("graduation_year", sa.SmallInteger(), nullable=True))
    op.create_check_constraint(
        op.f("ck_users_graduation_year_range"),
        "users",
        "graduation_year BETWEEN 1990 AND 2100",
    )


def downgrade():
    op.drop_constraint(op.f("ck_users_graduation_year_range"), "users", type_="check")
    op.drop_column("users", "graduation_year")
    for name in reversed(TEXT_COLUMNS):
        op.drop_column("users", name)
