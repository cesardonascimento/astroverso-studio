"""sem envio por WebDAV nem acervo no WebDAV: sai a tabela exports e as configurações deles"""
from alembic import op
import sqlalchemy as sa

revision = '0021'
down_revision = '0020'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index('ix_exports_output_version_id', table_name='exports')
    op.drop_table('exports')
    op.execute("DELETE FROM settings WHERE key IN ('acervo_storage', 'webdav_dir')")


def downgrade() -> None:
    op.create_table(
        'exports',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('output_version_id', sa.Integer(),
                  sa.ForeignKey('output_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('target', sa.String(32), nullable=False),
        sa.Column('state', sa.String(16), nullable=False),
        sa.Column('remote_path', sa.Text()),
        sa.Column('last_error', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_exports_output_version_id', 'exports', ['output_version_id'])
