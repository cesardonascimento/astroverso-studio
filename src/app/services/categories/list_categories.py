from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.models import Category


class ListCategories:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[Category]:
        child = aliased(Category)
        is_parent = select(child.id).where(child.parent_id == Category.id).exists()
        return list(self.session.scalars(select(Category).where(~is_parent).order_by(Category.name)))
