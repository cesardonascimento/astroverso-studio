from sqlalchemy.orm import Session

from app.dependencies import read_object
from app.lib.storage import ObjectStream
from app.services.accounts import GetAccount


class OpenChannelImage:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int, kind: str) -> ObjectStream:
        key = (GetAccount(self.session).execute(account_id).thumbnail_style or {}).get(f"{kind}_key")
        if not key:
            raise LookupError("imagem não encontrada")
        return read_object().execute(key)
