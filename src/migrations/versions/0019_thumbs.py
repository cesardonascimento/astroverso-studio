"""thumbs: pedidos, versões com variantes e ligação com jobs e custos"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0019'
down_revision = '0018'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'thumbnails',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('instance', sa.String(64), nullable=False),
        sa.Column('account_id', sa.Integer(), sa.ForeignKey('accounts.id', ondelete='SET NULL')),
        sa.Column('generation_id', sa.Integer(), sa.ForeignKey('generations.id', ondelete='SET NULL')),
        sa.Column('output_id', sa.Integer(), sa.ForeignKey('outputs.id', ondelete='SET NULL')),
        sa.Column('algorithm', sa.String(64), nullable=False),
        sa.Column('source', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('instructions', sa.Text(), nullable=False),
        sa.Column('look', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('analysis', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('history', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('state', sa.String(32), nullable=False),
        sa.Column('current_step', sa.String(64)),
        sa.Column('current_version', sa.Integer(), nullable=False),
        sa.Column('last_error', sa.Text()),
        sa.Column('cost_usd', sa.Numeric(10, 5), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        'thumbnail_versions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('thumbnail_id', sa.Integer(), sa.ForeignKey('thumbnails.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(16), nullable=False),
        sa.Column('request', sa.Text()),
        sa.Column('variants', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('chosen', sa.Integer()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('thumbnail_id', 'version'),
    )
    for table, column in (('thumbnails', 'instance'), ('thumbnails', 'account_id'), ('thumbnails', 'generation_id'),
                          ('thumbnail_versions', 'thumbnail_id')):
        op.create_index(f'ix_{table}_{column}', table, [column])
    op.add_column('jobs', sa.Column('thumbnail_id', sa.Integer(),
                                    sa.ForeignKey('thumbnails.id', ondelete='CASCADE')))
    op.create_index('ix_jobs_thumbnail_id', 'jobs', ['thumbnail_id'])
    op.add_column('llm_calls', sa.Column('thumbnail_id', sa.Integer(),
                                         sa.ForeignKey('thumbnails.id', ondelete='SET NULL')))
    op.create_index('ix_llm_calls_thumbnail_id', 'llm_calls', ['thumbnail_id'])


def downgrade() -> None:
    op.drop_index('ix_llm_calls_thumbnail_id', 'llm_calls')
    op.drop_column('llm_calls', 'thumbnail_id')
    op.drop_index('ix_jobs_thumbnail_id', 'jobs')
    op.drop_column('jobs', 'thumbnail_id')
    op.drop_table('thumbnail_versions')
    op.drop_table('thumbnails')
