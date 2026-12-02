from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import delete_object
from app.models import Account
from app.services.jobs import EnqueueJob
from app.services.thumbnails.channel_style import CUTOUT_REFERENCE_STEP, CutoutState


class RequestReferenceCutout:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account: Account) -> None:
        identity = dict(account.thumbnail_style or {})
        if identity.get("reference_cutout_key"):
            delete_object().execute(identity.pop("reference_cutout_key"))
        identity.pop("reference_cutout_error", None)
        identity["reference_cutout"] = CutoutState.PENDING
        account.thumbnail_style = identity
        EnqueueJob(self.session).execute(settings().instance_name, None, CUTOUT_REFERENCE_STEP,
                                         payload={"account_id": account.id})
