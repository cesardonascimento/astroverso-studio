"""sinais dos estudos"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('studies', sa.Column('signals', postgresql.JSONB(astext_type=sa.Text()), server_default='{}',
                                       nullable=False))


def downgrade() -> None:
    op.drop_column('studies', 'signals')
