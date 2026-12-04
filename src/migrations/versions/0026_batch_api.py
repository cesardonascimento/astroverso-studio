"""batch api: marca as chamadas ao Claude que foram pela Batch, pela metade do preço"""
from alembic import op
import sqlalchemy as sa

revision = '0026'
down_revision = '0025'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('llm_calls', sa.Column('batch', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column('llm_calls', 'batch')
