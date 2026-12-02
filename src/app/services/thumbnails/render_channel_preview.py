from app.models import Account
from app.services.thumbnails.render_style_preview import RenderStylePreview


class RenderChannelPreview:
    def execute(self, account: Account) -> bytes:
        identity = account.thumbnail_style or {}
        if not identity.get("style"):
            raise LookupError("o canal ainda não tem estilo de thumb")
        return RenderStylePreview().execute(identity)
