"""create users table

Revision ID: 58ebba1ac0f1
Revises: 834fdb9d0a33
Create Date: 2026-12-17 16:23:57.185714

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '58ebba1ac0f1'
down_revision: Union[str, Sequence[str], None] = '834fdb9d0a33'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# PostgreSQL ENUM type used by the "users" table.
# create_type=False prevents duplicate type creation/deletion by create_table/drop_table.
user_role_enum = postgresql.ENUM(
    'STUDENT', 'STAFF',
    name='user_role',
    create_type=False,
)


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()

    # 1. Create the enum type before the table.
    user_role_enum.create(bind, checkfirst=False)

    # 2. Create the users table.
    op.create_table('users',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('full_name', sa.String(length=120), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', user_role_enum, server_default='STUDENT', nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )

    # 3. Unique index on email (enforces one account per email).
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()

    # 1. Drop the index.
    op.drop_index(op.f('ix_users_email'), table_name='users')

    # 2. Drop the table.
    op.drop_table('users')

    # 3. Drop the enum type last.
    user_role_enum.drop(bind, checkfirst=False)
