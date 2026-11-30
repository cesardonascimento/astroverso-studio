"""estudos"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('studies',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('view', sa.String(length=32), nullable=False),
    sa.Column('country', sa.String(length=2), nullable=True),
    sa.Column('instance', sa.String(length=64), nullable=False),
    sa.Column('state', sa.String(length=16), nullable=False),
    sa.Column('model', sa.String(length=64), nullable=False),
    sa.Column('prompt_text', sa.Text(), nullable=False),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.Column('sources', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('web_searches', sa.Integer(), nullable=False),
    sa.Column('cost_usd', sa.Numeric(precision=10, scale=5), nullable=False),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_studies_view'), 'studies', ['view'], unique=False)
    op.create_table('study_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('study_id', sa.Integer(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('subject', sa.String(length=120), nullable=False),
    sa.Column('label', sa.String(length=200), nullable=False),
    sa.Column('category', sa.String(length=120), nullable=False),
    sa.Column('monetization_level', sa.String(length=16), nullable=False),
    sa.Column('monetization_score', sa.Integer(), nullable=False),
    sa.Column('hype_level', sa.String(length=16), nullable=True),
    sa.Column('hype_score', sa.Integer(), nullable=True),
    sa.Column('rationale', sa.Text(), nullable=False),
    sa.Column('details', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('sources', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.ForeignKeyConstraint(['study_id'], ['studies.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_study_items_study_id'), 'study_items', ['study_id'], unique=False)
    op.create_index(op.f('ix_study_items_subject'), 'study_items', ['subject'], unique=False)
    op.alter_column('jobs', 'generation_id', existing_type=sa.Integer(), nullable=True)
    op.add_column('jobs', sa.Column('study_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_jobs_study_id'), 'jobs', ['study_id'], unique=False)
    op.create_foreign_key('jobs_study_id_fkey', 'jobs', 'studies', ['study_id'], ['id'], ondelete='CASCADE')
    op.add_column('llm_calls', sa.Column('study_id', sa.Integer(), nullable=True))
    op.add_column('llm_calls', sa.Column('web_searches', sa.Integer(), server_default='0', nullable=False))
    op.create_index(op.f('ix_llm_calls_study_id'), 'llm_calls', ['study_id'], unique=False)
    op.create_foreign_key('llm_calls_study_id_fkey', 'llm_calls', 'studies', ['study_id'], ['id'],
                          ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('llm_calls_study_id_fkey', 'llm_calls', type_='foreignkey')
    op.drop_index(op.f('ix_llm_calls_study_id'), table_name='llm_calls')
    op.drop_column('llm_calls', 'web_searches')
    op.drop_column('llm_calls', 'study_id')
    op.drop_constraint('jobs_study_id_fkey', 'jobs', type_='foreignkey')
    op.drop_index(op.f('ix_jobs_study_id'), table_name='jobs')
    op.drop_column('jobs', 'study_id')
    op.alter_column('jobs', 'generation_id', existing_type=sa.Integer(), nullable=False)
    op.drop_index(op.f('ix_study_items_subject'), table_name='study_items')
    op.drop_index(op.f('ix_study_items_study_id'), table_name='study_items')
    op.drop_table('study_items')
    op.drop_index(op.f('ix_studies_view'), table_name='studies')
    op.drop_table('studies')
