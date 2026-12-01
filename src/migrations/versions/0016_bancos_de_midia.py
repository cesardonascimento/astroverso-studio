"""bancos de mídia"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0016'
down_revision = '0015'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'media_providers',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(length=100), nullable=False, unique=True),
        sa.Column('active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('api_key', sa.Text(), nullable=False, server_default=''),
        sa.Column('auth_in', sa.String(length=10), nullable=False, server_default='header'),
        sa.Column('auth_name', sa.String(length=100), nullable=False, server_default='Authorization'),
        sa.Column('auth_format', sa.String(length=200), nullable=False, server_default='{key}'),
        sa.Column('kinds', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('media_providers')
