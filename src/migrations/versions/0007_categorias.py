"""categorias"""
from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('categories',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=80), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('first_study_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['first_study_id'], ['studies.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('slug')
    )
    op.add_column('study_items', sa.Column('category_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_study_items_category_id'), 'study_items', ['category_id'], unique=False)
    op.create_foreign_key('study_items_category_id_fkey', 'study_items', 'categories', ['category_id'], ['id'],
                          ondelete='SET NULL')


def downgrade() -> None:
    op.drop_constraint('study_items_category_id_fkey', 'study_items', type_='foreignkey')
    op.drop_index(op.f('ix_study_items_category_id'), table_name='study_items')
    op.drop_column('study_items', 'category_id')
    op.drop_table('categories')
