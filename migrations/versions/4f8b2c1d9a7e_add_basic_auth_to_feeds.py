"""Add HTTP Basic auth credentials to feeds

Revision ID: 4f8b2c1d9a7e
Revises: 1c1a5790f8a0
Create Date: 2026-12-29 01:15:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '4f8b2c1d9a7e'
down_revision = '1c1a5790f8a0'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('feeds', schema=None) as batch_op:
        batch_op.add_column(sa.Column('auth_username', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('auth_password', sa.String(length=500), nullable=True))


def downgrade():
    with op.batch_alter_table('feeds', schema=None) as batch_op:
        batch_op.drop_column('auth_password')
        batch_op.drop_column('auth_username')
