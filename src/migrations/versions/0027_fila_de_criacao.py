"""fila de criação: jobs retidos (HELD) até processar e o pedido urgente na frente da fila"""
from alembic import op
import sqlalchemy as sa

revision = '0027'
down_revision = '0026'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('jobs', sa.Column('urgent', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.execute("UPDATE jobs SET state = 'QUEUED' WHERE state = 'HELD'")
    op.drop_column('jobs', 'urgent')
