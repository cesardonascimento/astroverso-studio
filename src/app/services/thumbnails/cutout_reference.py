from io import BytesIO

from PIL import Image
from sqlalchemy.orm import Session

from app.algorithms.thumbnails.shared import CutoutPeople
from app.dependencies import read_object, remove_background, upload_file
from app.services.accounts import GetAccount
from app.services.thumbnails.channel_style import CutoutState, channel_image_key


class CutoutReference:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int) -> str:
        account = GetAccount(self.session).execute(account_id)
        identity = dict(account.thumbnail_style or {})
        if not identity.get("reference_key"):
            identity.pop("reference_cutout", None)
            account.thumbnail_style = identity
            return "sem thumb de referência"
        reference = Image.open(BytesIO(b"".join(read_object().execute(identity["reference_key"]).chunks)))
        person = CutoutPeople(remove_background()).execute([reference])[0]
        if person is None:
            identity["reference_cutout"] = CutoutState.NO_PERSON
            account.thumbnail_style = identity
            return "nenhuma pessoa na referência"
        buffer = BytesIO()
        person.save(buffer, "PNG")
        buffer.seek(0)
        key = channel_image_key(account.id, "reference-cutout", "png")
        upload_file().execute(buffer, key, "image/png")
        identity.update(reference_cutout=CutoutState.DONE, reference_cutout_key=key)
        account.thumbnail_style = identity
        return "pessoa recortada"
