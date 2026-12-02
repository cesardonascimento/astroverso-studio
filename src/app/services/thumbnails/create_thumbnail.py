import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.algorithms.thumbnails import get_thumbnail_algorithm
from app.config import settings
from app.dependencies import copy_object
from app.models import Account, MediaItem, Thumbnail
from app.services.acervo.upload_to_acervo import AcervoUpload, UploadToAcervo
from app.services.catalog import GetNetwork, GetThumbnailStyle
from app.services.jobs import EnqueueJob
from app.services.thumbnails.channel_style import SUGGESTION_KEY, ImageUpload, InvalidChannelStyle
from app.services.thumbnails.store_request_image import StoreRequestImage

UPLOAD_FOLDER = "thumbs"
YOUTUBE_LINK = re.compile(r"^https?://(www\.|m\.)?(youtube\.com|youtu\.be)/", re.IGNORECASE)
COPIED_IMAGES = ("logo_key", "reference_key", "reference_cutout_key")


class InvalidThumbnail(ValueError):
    pass


@dataclass
class ThumbnailRequest:
    source_kind: str = "acervo"
    media_item_id: int | None = None
    url: str = ""
    upload: AcervoUpload | None = None
    account_id: int | None = None
    style: str = ""
    title: str = ""
    instructions: str = ""
    reference: ImageUpload | None = None


class CreateThumbnail:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, request: ThumbnailRequest) -> Thumbnail:
        account = self._account(request.account_id)
        look = self._look(account, request.style)
        source = self._source(request)
        style = GetThumbnailStyle().execute(look["style"])
        thumbnail = Thumbnail(instance=settings().instance_name, account_id=account.id if account else None,
                              algorithm=get_thumbnail_algorithm(style.algorithms[0]).id, source=source,
                              title=request.title.strip(), instructions=request.instructions.strip(), look={},
                              analysis={}, history=[])
        self.session.add(thumbnail)
        self.session.flush()
        thumbnail.look = self._copy_images(thumbnail.id, look, request.reference)
        first = get_thumbnail_algorithm(thumbnail.algorithm).steps[0]
        EnqueueJob(self.session).execute(thumbnail.instance, None, first.name, thumbnail_id=thumbnail.id)
        return thumbnail

    def _account(self, account_id: int | None) -> Account | None:
        if not account_id:
            return None
        account = self.session.get(Account, account_id)
        if account is None or GetNetwork().execute(account.network).thumbnail is None:
            raise InvalidThumbnail("escolha um canal de uma rede com thumbs")
        if not (account.thumbnail_style or {}).get("style"):
            raise InvalidThumbnail(f"o canal {account.name} ainda não tem identidade de thumb: defina na conta")
        return account

    def _look(self, account: Account | None, style_id: str) -> dict:
        if account is not None:
            identity = {key: value for key, value in account.thumbnail_style.items() if key != SUGGESTION_KEY}
            return {**identity, "network": account.network}
        try:
            style = GetThumbnailStyle().execute(style_id)
        except LookupError as error:
            raise InvalidThumbnail("sem canal, escolha um modelo de estilo") from error
        return {"style": style.id, "network": "youtube"}

    def _source(self, request: ThumbnailRequest) -> dict:
        if request.source_kind == "youtube":
            url = request.url.strip()
            if not YOUTUBE_LINK.match(url):
                raise InvalidThumbnail("cole um link do YouTube")
            return {"kind": "youtube", "url": url}
        if request.source_kind == "upload":
            if request.upload is None:
                raise InvalidThumbnail("escolha o arquivo do vídeo")
            name = UploadToAcervo(self.session).execute(UPLOAD_FOLDER, [request.upload])[0]
            path = f"{UPLOAD_FOLDER}/{name}"
            item = self.session.scalars(select(MediaItem).where(MediaItem.path == path)).first()
            return {"kind": "acervo", "media_item_id": item.id}
        item = self.session.get(MediaItem, request.media_item_id) if request.media_item_id else None
        if item is None or item.kind != "video":
            raise InvalidThumbnail("escolha um vídeo do acervo")
        return {"kind": "acervo", "media_item_id": item.id}

    def _copy_images(self, thumbnail_id: int, look: dict, reference: ImageUpload | None) -> dict:
        copied = dict(look)
        for name in COPIED_IMAGES:
            if copied.get(name):
                suffix = PurePosixPath(copied[name]).suffix
                copied[name] = copy_object().execute(copied[name],
                                                     f"thumbnails/{thumbnail_id}/{name.removesuffix('_key')}{suffix}")
        if reference is not None:
            try:
                copied["reference_key"] = StoreRequestImage().execute(thumbnail_id, reference)
            except InvalidChannelStyle as error:
                raise InvalidThumbnail(str(error)) from error
            copied.pop("reference_cutout_key", None)
        return copied
