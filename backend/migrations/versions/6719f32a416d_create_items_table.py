"""create items table

Revision ID: 6719f32a416d
Revises:
Create Date: 2026-12-17 11:56:06.744303

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '6719f32a416d'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# PostgreSQL ENUM types used by the "items" table.
# create_type=False stops SQLAlchemy from creating/dropping the types
# automatically with the table. They are created and dropped explicitly
# below, so each type is created exactly once and never left orphaned.
item_type_enum = postgresql.ENUM(
    'LOST', 'FOUND',
    name='item_type',
    create_type=False,
)
item_status_enum = postgresql.ENUM(
    'OPEN', 'CLAIMED', 'RETURNED',
    name='item_status',
    create_type=False,
)


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()

    # 1. Create the enum types first (the table depends on them).
    item_type_enum.create(bind, checkfirst=False)
    item_status_enum.create(bind, checkfirst=False)

    # 2. Create the table.
    op.create_table('items',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.String(length=150), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('item_type', item_type_enum, nullable=False),
    sa.Column('location', sa.String(length=200), nullable=False),
    sa.Column('event_date', sa.Date(), nullable=False),
    sa.Column('image_key', sa.String(length=1024), nullable=True),
    sa.Column('status', item_status_enum, server_default='OPEN', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )

    # 3. Create the indexes.
    op.create_index(op.f('ix_items_item_type'), 'items', ['item_type'], unique=False)
    op.create_index(op.f('ix_items_status'), 'items', ['status'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()

    # 1. Drop the indexes.
    op.drop_index(op.f('ix_items_status'), table_name='items')
    op.drop_index(op.f('ix_items_item_type'), table_name='items')

    # 2. Drop the table (it uses the enum types).
    op.drop_table('items')

    # 3. Drop the enum types last, in reverse order of creation.
    item_status_enum.drop(bind, checkfirst=False)
    item_type_enum.drop(bind, checkfirst=False)
