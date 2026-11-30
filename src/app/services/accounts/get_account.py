from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Account


class GetAccount:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int) -> Account:
        account = self.session.scalars(
            select(Account).where(Account.id == account_id).options(selectinload(Account.metrics))).first()
        if account is None:
            raise LookupError(f"conta {account_id} não encontrada")
        return account
