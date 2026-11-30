from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Account


class ListAccounts:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[Account]:
        query = (select(Account).where(Account.archived_at.is_(None)).options(selectinload(Account.metrics))
                 .order_by(Account.network, Account.name))
        return list(self.session.scalars(query))
