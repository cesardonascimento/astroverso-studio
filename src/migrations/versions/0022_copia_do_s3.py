"""cópia de uma via do S3 no WebDAV: arquivos já copiados e rodadas"""
from alembic import op
import sqlalchemy as sa

revision = '0022'
down_revision = '0021'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'mirror_files',
        sa.Column('key', sa.Text(), primary_key=True),
        sa.Column('size', sa.BigInteger(), nullable=False),
        sa.Column('etag', sa.String(128), nullable=False),
        sa.Column('synced_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        'mirror_runs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('state', sa.String(16), nullable=False),
        sa.Column('manual', sa.Boolean(), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True)),
        sa.Column('finished_at', sa.DateTime(timezone=True)),
        sa.Column('uploaded', sa.Integer(), nullable=False),
        sa.Column('deleted', sa.Integer(), nullable=False),
        sa.Column('failed', sa.Integer(), nullable=False),
        sa.Column('last_error', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('mirror_runs')
    op.drop_table('mirror_files')
