"""uma instância só: sai a coluna instance das tabelas e da fila"""
from alembic import op
import sqlalchemy as sa

revision = '0020'
down_revision = '0019'
branch_labels = None
depends_on = None

TABLES = ('generations', 'jobs', 'studies', 'growth_analyses', 'account_plans', 'thumbnails')


def upgrade() -> None:
    op.drop_index('jobs_claim_idx', table_name='jobs')
    op.drop_index('ix_generations_instance', table_name='generations')
    op.drop_index('ix_thumbnails_instance', table_name='thumbnails')
    for table in TABLES:
        op.drop_column(table, 'instance')
    op.create_index('jobs_claim_idx', 'jobs', ['state', 'run_after'])


def downgrade() -> None:
    op.drop_index('jobs_claim_idx', table_name='jobs')
    for table in TABLES:
        op.add_column(table, sa.Column('instance', sa.String(64), nullable=False, server_default='studio'))
        op.alter_column(table, 'instance', server_default=None)
    op.create_index('ix_thumbnails_instance', 'thumbnails', ['instance'])
    op.create_index('ix_generations_instance', 'generations', ['instance'])
    op.create_index('jobs_claim_idx', 'jobs', ['instance', 'state', 'run_after'])
