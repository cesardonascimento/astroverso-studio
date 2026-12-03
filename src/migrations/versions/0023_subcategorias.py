"""subcategorias: categorias com uma categoria-mãe, e as atuais agrupadas"""
from alembic import op
import sqlalchemy as sa

revision = '0023'
down_revision = '0022'
branch_labels = None
depends_on = None

GROUPS = {
    'esportes': ('Esportes', 'Modalidades esportivas, ligas, times e atletas.',
                 ['basquete', 'criquete', 'esportes-inverno', 'futebol', 'futebol-americano', 'rugby', 'tenis']),
    'musica': ('Música', 'Gêneros musicais, artistas e lançamentos.',
               ['k-pop', 'musica-classica-rock', 'musica-natalina', 'musica-pop', 'musica-sertaneja']),
    'cinema-tv': ('Cinema e TV', 'Filmes, séries, novelas e cultura pop.', ['cinema-series-geek', 'novelas-series']),
    'humor-viral': ('Humor e viral', 'Comédia, memes e desafios das redes.', ['humor', 'desafios-virais']),
    'politica-sociedade': ('Política e sociedade', 'Política, governo, segurança e o noticiário do país e do mundo.',
                           ['politica', 'politica-alema', 'politica-internacional', 'crimes-seguranca']),
    'dinheiro-consumo': ('Dinheiro e consumo', 'Economia, negócios, finanças e compras.',
                         ['economia-negocios', 'ofertas-compras-online']),
    'tecnologia-games': ('Tecnologia e games', 'Tecnologia, inteligência artificial e jogos eletrônicos.',
                         ['ia-tecnologia', 'games']),
    'estilo-de-vida': ('Estilo de vida', 'Comida e bebida, casamento, fé e o dia a dia.',
                       ['cafes-bebidas', 'casamento', 'espiritualidade']),
}

RENAMES = {
    'basquete': ('Basquete e NBA', 'Basquete'),
    'futebol-americano': ('Futebol americano (NFL e universitário)', 'Futebol americano'),
}


def upgrade() -> None:
    op.add_column('categories', sa.Column('parent_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_categories_parent_id'), 'categories', ['parent_id'], unique=False)
    op.create_foreign_key('categories_parent_id_fkey', 'categories', 'categories', ['parent_id'], ['id'],
                          ondelete='SET NULL')
    connection = op.get_bind()
    existing = {slug for (slug,) in connection.execute(sa.text('select slug from categories'))}
    for slug, (name, description, children) in GROUPS.items():
        present = [child for child in children if child in existing]
        if not present:
            continue
        parent_id = connection.execute(sa.text(
            'insert into categories (slug, name, description) values (:slug, :name, :description) '
            'on conflict (slug) do update set slug = excluded.slug returning id'),
            {'slug': slug, 'name': name, 'description': description}).scalar_one()
        connection.execute(sa.text('update categories set parent_id = :parent_id where slug = any(:children)'),
                           {'parent_id': parent_id, 'children': present})
    for slug, (old_name, name) in RENAMES.items():
        connection.execute(sa.text('update categories set name = :name where slug = :slug and name = :old_name'),
                           {'slug': slug, 'old_name': old_name, 'name': name})


def downgrade() -> None:
    connection = op.get_bind()
    for slug, (old_name, name) in RENAMES.items():
        connection.execute(sa.text('update categories set name = :old_name where slug = :slug and name = :name'),
                           {'slug': slug, 'old_name': old_name, 'name': name})
    connection.execute(sa.text('delete from categories where id in (select parent_id from categories '
                               'where parent_id is not null)'))
    op.drop_constraint('categories_parent_id_fkey', 'categories', type_='foreignkey')
    op.drop_index(op.f('ix_categories_parent_id'), table_name='categories')
    op.drop_column('categories', 'parent_id')
