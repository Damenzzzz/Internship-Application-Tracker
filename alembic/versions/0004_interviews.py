import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "interviews",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("interviewer", sa.String(length=120), server_default="", nullable=False),
        sa.Column("location", sa.String(length=200), server_default="", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "kind IN ('Phone screen', 'Technical', 'HR', 'Onsite', 'Final')",
            name=op.f("ck_interviews_kind"),
        ),
        sa.CheckConstraint("char_length(notes) <= 1000", name=op.f("ck_interviews_notes_length")),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            name=op.f("fk_interviews_application_id_applications"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interviews")),
    )
    op.create_index(
        "ix_interviews_application_id_scheduled_at",
        "interviews",
        ["application_id", "scheduled_at"],
        unique=False,
    )


def downgrade():
    op.drop_index("ix_interviews_application_id_scheduled_at", table_name="interviews")
    op.drop_table("interviews")
