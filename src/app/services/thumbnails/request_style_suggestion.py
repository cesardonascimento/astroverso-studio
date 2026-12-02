from sqlalchemy.orm import Session

from app.config import settings
from app.services.accounts import GetAccount
from app.services.catalog import GetNetwork
from app.services.jobs import EnqueueJob
from app.services.thumbnails.channel_style import (SUGGEST_STYLE_STEP, SUGGESTION_KEY, InvalidChannelStyle,
                                                   SuggestionState)


class RequestStyleSuggestion:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int) -> None:
        account = GetAccount(self.session).execute(account_id)
        if GetNetwork().execute(account.network).thumbnail is None:
            raise InvalidChannelStyle("esta rede não usa thumbs")
        identity = dict(account.thumbnail_style or {})
        if (identity.get(SUGGESTION_KEY) or {}).get("state") == SuggestionState.PENDING:
            raise InvalidChannelStyle("a pesquisa deste canal já está na fila")
        identity[SUGGESTION_KEY] = {"state": SuggestionState.PENDING}
        account.thumbnail_style = identity
        EnqueueJob(self.session).execute(settings().instance_name, None, SUGGEST_STYLE_STEP,
                                         payload={"account_id": account.id})
