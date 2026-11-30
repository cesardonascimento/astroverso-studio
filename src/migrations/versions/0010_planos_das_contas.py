"""planos das contas"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('account_plans',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('account_id', sa.Integer(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('origin', sa.String(length=16), nullable=False),
    sa.Column('state', sa.String(length=16), nullable=False),
    sa.Column('instance', sa.String(length=64), nullable=False),
    sa.Column('growth_analysis_id', sa.Integer(), nullable=True),
    sa.Column('goal', sa.String(length=64), nullable=False),
    sa.Column('country', sa.String(length=2), nullable=False),
    sa.Column('niche_key', sa.String(length=80), nullable=False),
    sa.Column('niche_name', sa.String(length=120), nullable=False),
    sa.Column('audience', sa.Text(), nullable=False),
    sa.Column('editorial_line', sa.Text(), nullable=False),
    sa.Column('role', sa.Text(), nullable=False),
    sa.Column('videos_per_week', sa.Integer(), nullable=False),
    sa.Column('strategies', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('phases', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('current_phase', sa.Integer(), nullable=False),
    sa.Column('phase_started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.Column('request', sa.Text(), nullable=False),
    sa.Column('sources', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('prompt_text', sa.Text(), nullable=False),
    sa.Column('model', sa.String(length=64), nullable=False),
    sa.Column('effort', sa.String(length=16), nullable=False),
    sa.Column('parameters', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('web_searches', sa.Integer(), nullable=False),
    sa.Column('web_fetches', sa.Integer(), nullable=False),
    sa.Column('cost_usd', sa.Numeric(precision=10, scale=5), nullable=False),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['growth_analysis_id'], ['growth_analyses.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_account_plans_account_id'), 'account_plans', ['account_id'], unique=False)
    op.add_column('accounts', sa.Column('planned', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('growth_analyses', sa.Column('chosen_goal', sa.String(length=64), nullable=True))
    op.add_column('growth_analyses', sa.Column('chosen_at', sa.DateTime(timezone=True), nullable=True))
    for table, ondelete in (('jobs', 'CASCADE'), ('llm_calls', 'SET NULL')):
        op.add_column(table, sa.Column('account_plan_id', sa.Integer(), nullable=True))
        op.create_index(op.f(f'ix_{table}_account_plan_id'), table, ['account_plan_id'], unique=False)
        op.create_foreign_key(f'{table}_account_plan_id_fkey', table, 'account_plans', ['account_plan_id'], ['id'],
                              ondelete=ondelete)


def downgrade() -> None:
    for table in ('jobs', 'llm_calls'):
        op.drop_constraint(f'{table}_account_plan_id_fkey', table, type_='foreignkey')
        op.drop_index(op.f(f'ix_{table}_account_plan_id'), table_name=table)
        op.drop_column(table, 'account_plan_id')
    op.drop_column('growth_analyses', 'chosen_at')
    op.drop_column('growth_analyses', 'chosen_goal')
    op.drop_column('accounts', 'planned')
    op.drop_index(op.f('ix_account_plans_account_id'), table_name='account_plans')
    op.drop_table('account_plans')
