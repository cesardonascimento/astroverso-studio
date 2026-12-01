"""preferências do criador"""
from alembic import op
import sqlalchemy as sa

revision = '0012'
down_revision = '0011'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('growth_analyses', sa.Column('preferences', sa.Text(), server_default='', nullable=False))


def downgrade() -> None:
    op.drop_column('growth_analyses', 'preferences')
