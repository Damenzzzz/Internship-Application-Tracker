from alembic import op
import sqlalchemy as sa


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('email = lower(btrim(email))', name=op.f('ck_users_email_normalised')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email'))
    )
    op.create_table('applications',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('company', sa.String(length=120), nullable=False),
    sa.Column('position', sa.String(length=120), nullable=False),
    sa.Column('deadline', sa.Date(), nullable=False),
    sa.Column('notes', sa.Text(), server_default='', nullable=False),
    sa.Column('status', sa.String(length=20), server_default='Planned', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('Planned', 'Applied', 'Interview', 'Offer', 'Accepted', 'Declined', 'Rejected')", name=op.f('ck_applications_status')),
    sa.CheckConstraint('char_length(btrim(company)) > 0', name=op.f('ck_applications_company_nonblank')),
    sa.CheckConstraint('char_length(btrim(position)) > 0', name=op.f('ck_applications_position_nonblank')),
    sa.CheckConstraint('char_length(notes) <= 2000', name=op.f('ck_applications_notes_length')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_applications_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_applications'))
    )
    op.create_index('ix_applications_user_id_deadline', 'applications', ['user_id', 'deadline'], unique=False)
    op.create_index('ix_applications_user_id_status', 'applications', ['user_id', 'status'], unique=False)
    op.create_table('status_history',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('application_id', sa.Integer(), nullable=False),
    sa.Column('from_status', sa.String(length=20), nullable=True),
    sa.Column('to_status', sa.String(length=20), nullable=False),
    sa.Column('changed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("from_status IN ('Planned', 'Applied', 'Interview', 'Offer', 'Accepted', 'Declined', 'Rejected')", name=op.f('ck_status_history_from_status')),
    sa.CheckConstraint("to_status IN ('Planned', 'Applied', 'Interview', 'Offer', 'Accepted', 'Declined', 'Rejected')", name=op.f('ck_status_history_to_status')),
    sa.CheckConstraint('from_status IS NULL OR from_status <> to_status', name=op.f('ck_status_history_status_changed')),
    sa.ForeignKeyConstraint(['application_id'], ['applications.id'], name=op.f('fk_status_history_application_id_applications'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_status_history'))
    )
    op.create_index('ix_status_history_application_id_changed_at', 'status_history', ['application_id', 'changed_at'], unique=False)


def downgrade():
    op.drop_index('ix_status_history_application_id_changed_at', table_name='status_history')
    op.drop_table('status_history')
    op.drop_index('ix_applications_user_id_status', table_name='applications')
    op.drop_index('ix_applications_user_id_deadline', table_name='applications')
    op.drop_table('applications')
    op.drop_table('users')
