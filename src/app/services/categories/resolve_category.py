from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category
from app.services.categories.category_slug import category_slug


class ResolveCategory:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, key: str, name: str, description: str, study_id: int | None = None) -> Category:
        slug = category_slug(key) or category_slug(name)
        category = self.session.scalars(select(Category).where(Category.slug == slug)).first()
        if category is None:
            category = Category(slug=slug, name=name.strip() or slug, description=description.strip(),
                                first_study_id=study_id)
            self.session.add(category)
            self.session.flush()
        return category
