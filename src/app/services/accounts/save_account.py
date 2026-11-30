from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.lib.countries import ListCountries
from app.models import Account
from app.services.accounts.get_account import GetAccount
from app.services.accounts.invalid_account import InvalidAccount
from app.services.catalog import GetNetwork


@dataclass
class AccountForm:
    network: str = ""
    name: str = ""
    handle: str = ""
    markets: list[str] = field(default_factory=list)
    notes: str = ""


class SaveAccount:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, form: AccountForm, account_id: int | None = None) -> Account:
        name = form.name.strip()
        if not name:
            raise InvalidAccount("dê um nome para a conta")
        try:
            GetNetwork().execute(form.network)
        except LookupError as error:
            raise InvalidAccount(str(error)) from error
        markets = self._markets(form.markets)
        account = GetAccount(self.session).execute(account_id) if account_id else Account()
        account.network = form.network
        account.name = name
        account.handle = form.handle.strip().lstrip("@")
        account.planned = account.planned and not account.handle
        account.markets = markets
        account.notes = form.notes.strip()
        self.session.add(account)
        self.session.flush()
        return account

    def _markets(self, codes: list[str]) -> list[str]:
        known = {country.code for country in ListCountries().execute()}
        markets = list(dict.fromkeys(code.strip().upper() for code in codes if code.strip()))
        if not markets:
            raise InvalidAccount("escolha pelo menos um mercado-alvo")
        unknown = [code for code in markets if code not in known]
        if unknown:
            raise InvalidAccount(f"mercado desconhecido: {', '.join(unknown)}")
        return markets
