"""modelos por tarefa: o modelo das gerações vira o dos cortes, no Sonnet recomendado pelo estudo de custos"""
from alembic import op

revision = '0025'
down_revision = '0024'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE settings SET key = 'cut_model' WHERE key = 'llm_model'")
    op.execute("UPDATE settings SET value = 'claude-sonnet-5-5' WHERE key = 'cut_model' AND value = 'claude-opus-5-5'")


def downgrade() -> None:
    op.execute("UPDATE settings SET key = 'llm_model' WHERE key = 'cut_model'")
