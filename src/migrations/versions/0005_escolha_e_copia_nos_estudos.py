"""escolha e cópia nos estudos"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('studies', sa.Column('subjects', postgresql.JSONB(astext_type=sa.Text()), server_default='[]',
                                       nullable=False))
    op.add_column('studies', sa.Column('effort', sa.String(length=16), server_default='', nullable=False))
    op.add_column('studies', sa.Column('max_web_searches', sa.Integer(), server_default='0', nullable=False))
    op.add_column('study_items', sa.Column('measured_in_study_id', sa.Integer(), nullable=True))
    op.create_foreign_key('study_items_measured_in_study_id_fkey', 'study_items', 'studies',
                          ['measured_in_study_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('study_items_measured_in_study_id_fkey', 'study_items', type_='foreignkey')
    op.drop_column('study_items', 'measured_in_study_id')
    op.drop_column('studies', 'max_web_searches')
    op.drop_column('studies', 'effort')
    op.drop_column('studies', 'subjects')
