from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.services.jobs import EnqueueJob
from app.services.thumbnails.channel_style import LEARN_AB_STEP
from app.services.thumbnails.get_thumbnail import GetThumbnail

SUM_TOLERANCE = 2.0


class InvalidAbTest(ValueError):
    pass


class RecordAbTest:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, thumbnail_id: int, shares: dict[int, float | None]) -> None:
        thumbnail = GetThumbnail(self.session).execute(thumbnail_id)
        version = thumbnail.version
        if version is None:
            raise InvalidAbTest("a thumb ainda não tem variantes")
        tested = {number: share for number, share in shares.items()
                  if share is not None and 1 <= number <= len(version.variants)}
        if len(tested) < 2:
            raise InvalidAbTest("preencha a porcentagem de pelo menos duas variantes testadas")
        if any(share < 0 or share > 100 for share in tested.values()):
            raise InvalidAbTest("cada porcentagem fica entre 0 e 100")
        if abs(sum(tested.values()) - 100) > SUM_TOLERANCE:
            raise InvalidAbTest(f"as porcentagens somam {sum(tested.values()):.1f}%; o YouTube mostra partes que "
                                "somam 100%")
        thumbnail.analysis = {**thumbnail.analysis, "ab_test": {
            "version": version.version, "shares": {str(number): share for number, share in sorted(tested.items())},
            "recorded_at": datetime.now(timezone.utc).isoformat()}}
        if thumbnail.account_id is not None:
            EnqueueJob(self.session).execute(None, LEARN_AB_STEP, payload={"account_id": thumbnail.account_id},
                                             urgent=True)
