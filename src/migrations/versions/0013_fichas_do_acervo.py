"""fichas do acervo"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'media_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('path', sa.String(length=1024), nullable=False),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('size', sa.BigInteger(), nullable=False),
        sa.Column('duration', sa.Float(), nullable=True),
        sa.Column('width', sa.Integer(), nullable=True),
        sa.Column('height', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=300), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('tags', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('transcript', sa.Text(), nullable=False),
        sa.Column('state', sa.String(length=16), nullable=False),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('cost_usd', sa.Numeric(precision=10, scale=5), nullable=False),
        sa.Column('described_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('path'),
    )
    op.add_column('jobs', sa.Column('media_item_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_jobs_media_item_id'), 'jobs', ['media_item_id'], unique=False)
    op.create_foreign_key(None, 'jobs', 'media_items', ['media_item_id'], ['id'], ondelete='CASCADE')
    op.add_column('llm_calls', sa.Column('media_item_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_llm_calls_media_item_id'), 'llm_calls', ['media_item_id'], unique=False)
    op.create_foreign_key(None, 'llm_calls', 'media_items', ['media_item_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('llm_calls_media_item_id_fkey', 'llm_calls', type_='foreignkey')
    op.drop_index(op.f('ix_llm_calls_media_item_id'), table_name='llm_calls')
    op.drop_column('llm_calls', 'media_item_id')
    op.drop_constraint('jobs_media_item_id_fkey', 'jobs', type_='foreignkey')
    op.drop_index(op.f('ix_jobs_media_item_id'), table_name='jobs')
    op.drop_column('jobs', 'media_item_id')
    op.drop_table('media_items')
