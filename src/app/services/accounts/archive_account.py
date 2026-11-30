from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models import Account
from app.services.accounts.get_account import GetAccount


class ArchiveAccount:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int) -> Account:
        account = GetAccount(self.session).execute(account_id)
        account.archived_at = datetime.now(UTC)
        return account
