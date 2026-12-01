"""momentos dos vídeos do acervo"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('media_items', sa.Column('moments', postgresql.JSONB(astext_type=sa.Text()),
                                           server_default='[]', nullable=False))


def downgrade() -> None:
    op.drop_column('media_items', 'moments')
