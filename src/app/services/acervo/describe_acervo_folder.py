from sqlalchemy.orm import Session

from app.models import MediaState
from app.services.acervo.list_acervo import ListAcervo
from app.services.acervo.request_description import RequestDescription


class DescribeAcervoFolder:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, path: str) -> int:
        folder = ListAcervo(self.session).execute(path)
        missing = [item.path for item in folder.files
                   if item.media is None or item.media.state == MediaState.FAILED]
        return RequestDescription(self.session).execute(missing)
