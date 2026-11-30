"""análises de crescimento"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('growth_analyses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('instance', sa.String(length=64), nullable=False),
    sa.Column('state', sa.String(length=16), nullable=False),
    sa.Column('model', sa.String(length=64), nullable=False),
    sa.Column('effort', sa.String(length=16), nullable=False),
    sa.Column('goals', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('parameters', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('context', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('precedents', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('paths', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.Column('sources', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('prompt_text', sa.Text(), nullable=False),
    sa.Column('web_searches', sa.Integer(), nullable=False),
    sa.Column('web_fetches', sa.Integer(), nullable=False),
    sa.Column('cost_usd', sa.Numeric(precision=10, scale=5), nullable=False),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.add_column('jobs', sa.Column('growth_analysis_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_jobs_growth_analysis_id'), 'jobs', ['growth_analysis_id'], unique=False)
    op.create_foreign_key('jobs_growth_analysis_id_fkey', 'jobs', 'growth_analyses', ['growth_analysis_id'], ['id'],
                          ondelete='CASCADE')
    op.add_column('llm_calls', sa.Column('growth_analysis_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_llm_calls_growth_analysis_id'), 'llm_calls', ['growth_analysis_id'], unique=False)
    op.create_foreign_key('llm_calls_growth_analysis_id_fkey', 'llm_calls', 'growth_analyses',
                          ['growth_analysis_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('llm_calls_growth_analysis_id_fkey', 'llm_calls', type_='foreignkey')
    op.drop_index(op.f('ix_llm_calls_growth_analysis_id'), table_name='llm_calls')
    op.drop_column('llm_calls', 'growth_analysis_id')
    op.drop_constraint('jobs_growth_analysis_id_fkey', 'jobs', type_='foreignkey')
    op.drop_index(op.f('ix_jobs_growth_analysis_id'), table_name='jobs')
    op.drop_column('jobs', 'growth_analysis_id')
    op.drop_table('growth_analyses')
