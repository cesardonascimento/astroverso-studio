from sqlalchemy.orm import Session

from app.models import AccountMetric, MetricSource
from app.services.accounts.get_account import GetAccount
from app.services.accounts.invalid_account import InvalidAccount


def _count(label: str, value: str) -> int | None:
    digits = value.strip().replace(".", "").replace(" ", "")
    if not digits:
        return None
    if not digits.isdigit():
        raise InvalidAccount(f"{label}: use só números")
    return int(digits)


class RecordMetrics:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int, followers: str, views_30d: str) -> AccountMetric:
        account = GetAccount(self.session).execute(account_id)
        metric = AccountMetric(account_id=account.id, followers=_count("seguidores", followers),
                               views_30d=_count("views em 30 dias", views_30d), source=MetricSource.MANUAL)
        if metric.followers is None and metric.views_30d is None:
            raise InvalidAccount("preencha os seguidores, as views em 30 dias ou os dois")
        self.session.add(metric)
        self.session.flush()
        self.session.refresh(account)
        return metric
