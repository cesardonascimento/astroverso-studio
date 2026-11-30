"""estudos em etapas"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('studies', sa.Column('parameters', postgresql.JSONB(astext_type=sa.Text()), server_default='{}',
                                       nullable=False))
    op.add_column('studies', sa.Column('web_fetches', sa.Integer(), server_default='0', nullable=False))
    op.add_column('llm_calls', sa.Column('web_fetches', sa.Integer(), server_default='0', nullable=False))
    op.execute("UPDATE studies SET parameters = jsonb_build_object('web_searches', max_web_searches)")


def downgrade() -> None:
    op.drop_column('llm_calls', 'web_fetches')
    op.drop_column('studies', 'web_fetches')
    op.drop_column('studies', 'parameters')
