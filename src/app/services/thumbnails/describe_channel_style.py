from dataclasses import dataclass

from app.models import Account
from app.services.catalog import GetNetwork, GetThumbnailStyle, ThumbnailStyle
from app.services.thumbnails.channel_style import (LOGO_POSITIONS, SUGGESTION_KEY, ChannelStyleForm,
                                                   SuggestionState)


SUGGESTED_FIELDS = ("style", "font", "text_color", "highlight_color", "accent_color", "notes")


@dataclass
class ChannelStyle:
    enabled: bool
    style: ThumbnailStyle | None
    form: ChannelStyleForm
    logo_position_label: str
    has_logo: bool
    has_reference: bool
    reference_cutout: str = ""
    reference_cutout_error: str = ""
    suggestion: dict | None = None


class DescribeChannelStyle:
    def execute(self, account: Account, use_suggestion: bool = False) -> ChannelStyle:
        saved = account.thumbnail_style or {}
        suggestion = saved.get(SUGGESTION_KEY)
        values = dict(saved)
        if use_suggestion and suggestion and suggestion.get("state") == SuggestionState.DONE:
            values.update({key: value for key, value in suggestion.items()
                           if key in SUGGESTED_FIELDS and value})
        style = self._style(saved.get("style", ""))
        form = ChannelStyleForm(style=values.get("style", ""), font=values.get("font", ""),
                                text_color=values.get("text_color", ""),
                                highlight_color=values.get("highlight_color", ""),
                                accent_color=values.get("accent_color", ""),
                                logo_position=values.get("logo_position", "inferior-direito"),
                                notes=values.get("notes", ""), faces_folder=values.get("faces_folder", ""))
        return ChannelStyle(enabled=self._enabled(account.network), style=style, form=form,
                            logo_position_label=LOGO_POSITIONS.get(form.logo_position, ""),
                            has_logo=bool(saved.get("logo_key")), has_reference=bool(saved.get("reference_key")),
                            reference_cutout=saved.get("reference_cutout", ""),
                            reference_cutout_error=saved.get("reference_cutout_error", ""), suggestion=suggestion)

    def _enabled(self, network: str) -> bool:
        try:
            return GetNetwork().execute(network).thumbnail is not None
        except LookupError:
            return False

    def _style(self, style_id: str) -> ThumbnailStyle | None:
        try:
            return GetThumbnailStyle().execute(style_id) if style_id else None
        except LookupError:
            return None
