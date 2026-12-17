"""add ownership foreign keys to items and claims

Revision ID: 60e2f8b80bac
Revises: 58ebba1ac0f1
Create Date: 2026-12-17 17:25:48.630840

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '60e2f8b80bac'
down_revision: Union[str, Sequence[str], None] = '58ebba1ac0f1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('claims', sa.Column('claimant_user_id', sa.Uuid(), nullable=True))
    op.create_index(op.f('ix_claims_claimant_user_id'), 'claims', ['claimant_user_id'], unique=False)
    op.create_foreign_key(
        'fk_claims_claimant_user_id_users',
        'claims',
        'users',
        ['claimant_user_id'],
        ['id'],
        ondelete='SET NULL',
    )

    op.add_column('items', sa.Column('created_by_user_id', sa.Uuid(), nullable=True))
    op.create_index(op.f('ix_items_created_by_user_id'), 'items', ['created_by_user_id'], unique=False)
    op.create_foreign_key(
        'fk_items_created_by_user_id_users',
        'items',
        'users',
        ['created_by_user_id'],
        ['id'],
        ondelete='SET NULL',
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_items_created_by_user_id_users', 'items', type_='foreignkey')
    op.drop_index(op.f('ix_items_created_by_user_id'), table_name='items')
    op.drop_column('items', 'created_by_user_id')

    op.drop_constraint('fk_claims_claimant_user_id_users', 'claims', type_='foreignkey')
    op.drop_index(op.f('ix_claims_claimant_user_id'), table_name='claims')
    op.drop_column('claims', 'claimant_user_id')
