from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category


class ListCategories:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[Category]:
        return list(self.session.scalars(select(Category).order_by(Category.name)))
