"""create claims table

Revision ID: 834fdb9d0a33
Revises: 6719f32a416d
Create Date: 2026-12-17 14:25:57.899712

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '834fdb9d0a33'
down_revision: Union[str, Sequence[str], None] = '6719f32a416d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# PostgreSQL ENUM type used by the "claims" table.
# create_type=False prevents duplicate type creation/deletion by create_table/drop_table.
claim_status_enum = postgresql.ENUM(
    'PENDING', 'APPROVED', 'REJECTED',
    name='claim_status',
    create_type=False,
)


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()

    # 1. Create the enum type before the table.
    claim_status_enum.create(bind, checkfirst=False)

    # 2. Create the claims table.
    op.create_table('claims',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('item_id', sa.Uuid(), nullable=False),
    sa.Column('claimant_name', sa.String(length=120), nullable=False),
    sa.Column('claimant_contact', sa.String(length=200), nullable=False),
    sa.Column('proof_description', sa.Text(), nullable=False),
    sa.Column('status', claim_status_enum, server_default='PENDING', nullable=False),
    sa.Column('reviewer_note', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['item_id'], ['items.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )

    # 3. Create the indexes (including the partial unique index for one APPROVED claim per item).
    op.create_index(op.f('ix_claims_item_id'), 'claims', ['item_id'], unique=False)
    op.create_index(op.f('ix_claims_status'), 'claims', ['status'], unique=False)
    op.create_index('uq_claims_one_approved_per_item', 'claims', ['item_id'], unique=True, postgresql_where=sa.text("status = 'APPROVED'"), sqlite_where=sa.text("status = 'APPROVED'"))


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()

    # 1. Drop indexes.
    op.drop_index('uq_claims_one_approved_per_item', table_name='claims', postgresql_where=sa.text("status = 'APPROVED'"), sqlite_where=sa.text("status = 'APPROVED'"))
    op.drop_index(op.f('ix_claims_status'), table_name='claims')
    op.drop_index(op.f('ix_claims_item_id'), table_name='claims')

    # 2. Drop the table.
    op.drop_table('claims')

    # 3. Drop the enum type last.
    claim_status_enum.drop(bind, checkfirst=False)
