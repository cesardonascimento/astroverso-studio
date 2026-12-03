from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category
from app.services.categories.category_slug import category_slug


class ResolveCategory:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, key: str, name: str, description: str, study_id: int | None = None, parent_key: str = "",
                parent_name: str = "") -> Category:
        slug = category_slug(key) or category_slug(name)
        category = self._find(slug)
        if category is None:
            category = Category(slug=slug, name=name.strip() or slug, description=description.strip(),
                                first_study_id=study_id)
            self.session.add(category)
            self.session.flush()
        if category.parent_id is None and not self._is_parent(category):
            parent = self._parent(category_slug(parent_key) or category_slug(parent_name), parent_name, slug)
            category.parent_id = parent.id if parent else None
            self.session.flush()
        return category

    def _parent(self, slug: str, name: str, child_slug: str) -> Category | None:
        if not slug or slug == child_slug:
            return None
        parent = self._find(slug)
        if parent is None:
            parent = Category(slug=slug, name=name.strip() or slug)
            self.session.add(parent)
            self.session.flush()
            return parent
        return parent if self._is_parent(parent) else None

    def _find(self, slug: str) -> Category | None:
        return self.session.scalars(select(Category).where(Category.slug == slug)).first()

    def _is_parent(self, category: Category) -> bool:
        return self.session.scalars(select(Category.id).where(Category.parent_id == category.id)).first() is not None
