"""busca no acervo e dados dos jobs"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0017'
down_revision = '0016'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.add_column('jobs', sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), server_default='{}',
                                    nullable=False))


def downgrade() -> None:
    op.drop_column('jobs', 'payload')
