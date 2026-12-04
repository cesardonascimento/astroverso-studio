"""cache de prompt: tokens gravados e lidos do cache em cada chamada ao Claude"""
from alembic import op
import sqlalchemy as sa

revision = '0024'
down_revision = '0023'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('llm_calls', sa.Column('cache_write_tokens', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('llm_calls', sa.Column('cache_read_tokens', sa.Integer(), nullable=False, server_default='0'))


def downgrade() -> None:
    op.drop_column('llm_calls', 'cache_read_tokens')
    op.drop_column('llm_calls', 'cache_write_tokens')
