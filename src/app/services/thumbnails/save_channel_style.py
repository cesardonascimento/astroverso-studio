import re

from sqlalchemy.orm import Session

from app.dependencies import delete_object, upload_file
from app.models import Account
from app.services.accounts import GetAccount
from app.services.acervo.acervo_path import InvalidAcervoItem, clean_path
from app.services.catalog import GetNetwork, GetThumbnailFont, GetThumbnailStyle
from app.services.thumbnails.channel_style import (CHANNEL_IMAGES, LOGO_POSITIONS, ChannelStyleForm, ImageUpload,
                                                   InvalidChannelStyle, channel_image_key, image_extension)
from app.services.thumbnails.request_reference_cutout import RequestReferenceCutout

HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


class SaveChannelStyle:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int, form: ChannelStyleForm) -> Account:
        account = GetAccount(self.session).execute(account_id)
        if GetNetwork().execute(account.network).thumbnail is None:
            raise InvalidChannelStyle("esta rede não usa thumbs")
        try:
            style = GetThumbnailStyle().execute(form.style)
        except LookupError as error:
            raise InvalidChannelStyle("escolha um modelo de estilo") from error
        font = self._font(form.font, style.font)
        if form.logo_position not in LOGO_POSITIONS:
            raise InvalidChannelStyle("posição do logo desconhecida")
        saved = dict(account.thumbnail_style or {})
        for kind in CHANNEL_IMAGES:
            if kind in form.images:
                saved[f"{kind}_key"] = self._store(account.id, kind, form.images[kind], saved.get(f"{kind}_key"))
            elif kind in form.removed and saved.get(f"{kind}_key"):
                delete_object().execute(saved.pop(f"{kind}_key"))
        saved.update(style=style.id, font=font, logo_position=form.logo_position, notes=form.notes.strip(),
                     faces_folder=self._folder(form.faces_folder),
                     text_color=self._color(form.text_color, style.text_color, "do texto"),
                     highlight_color=self._color(form.highlight_color, style.highlight_color, "de realce"),
                     accent_color=self._color(form.accent_color, style.accent_color, "de destaque"))
        account.thumbnail_style = saved
        if "reference" in form.images:
            RequestReferenceCutout(self.session).execute(account)
        elif "reference" in form.removed:
            self._forget_cutout(account)
        self.session.flush()
        return account

    def _forget_cutout(self, account: Account) -> None:
        identity = dict(account.thumbnail_style)
        if identity.get("reference_cutout_key"):
            delete_object().execute(identity["reference_cutout_key"])
        for key in ("reference_cutout_key", "reference_cutout", "reference_cutout_error"):
            identity.pop(key, None)
        account.thumbnail_style = identity

    def _font(self, name: str, default: str) -> str:
        try:
            return GetThumbnailFont().execute(name.strip() or default).name
        except LookupError as error:
            raise InvalidChannelStyle(str(error)) from error

    def _color(self, value: str, default: str, name: str) -> str:
        color = value.strip() or default
        if not HEX_COLOR.match(color):
            raise InvalidChannelStyle(f"a cor {name} precisa estar no formato #RRGGBB")
        return color.upper()

    def _store(self, account_id: int, kind: str, image: ImageUpload, previous: str | None) -> str:
        key = channel_image_key(account_id, kind, image_extension(image))
        upload_file().execute(image.file, key, image.content_type)
        if previous and previous != key:
            delete_object().execute(previous)
        return key

    def _folder(self, folder: str) -> str:
        if not folder.strip():
            return ""
        try:
            return clean_path(folder)
        except InvalidAcervoItem as error:
            raise InvalidChannelStyle(f"pasta do banco de rostos inválida: {error}") from error
