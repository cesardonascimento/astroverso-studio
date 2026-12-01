import hashlib
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape

from app.config import APP_DIR, settings
from app.services.settings import studio_settings

templates = Jinja2Templates(directory=APP_DIR / "views")


def local_time(value: datetime | None, pattern: str = "%d/%m %H:%M") -> str:
    if value is None:
        return ""
    return value.astimezone(ZoneInfo(settings().tz)).strftime(pattern)


templates.env.filters["local_time"] = local_time
templates.env.globals["instance_name"] = lambda: settings().instance_name
templates.env.globals["creator_country"] = lambda: studio_settings().creator_country


def pop_flash(request) -> dict | None:
    return request.session.pop("flash", None)


templates.env.globals["pop_flash"] = pop_flash


def clock(seconds: float | None) -> str:
    if seconds is None:
        return ""
    minutes, rest = divmod(max(float(seconds), 0), 60)
    hours, minutes = divmod(int(minutes), 60)
    return f"{hours}:{minutes:02d}:{rest:04.1f}" if hours else f"{minutes}:{rest:04.1f}"


templates.env.filters["clock"] = clock


def thousands(value: int | None) -> str:
    return "—" if value is None else f"{value:,}".replace(",", ".")


templates.env.filters["thousands"] = thousands


@lru_cache
def icon_svg(name: str, css_class: str) -> Markup:
    svg = (APP_DIR / "views" / "icons" / f"{name}.svg").read_text(encoding="utf-8")
    return Markup(svg.replace("<svg", f'<svg class="{escape(css_class)}"', 1))


templates.env.globals["icon_svg"] = icon_svg


@lru_cache
def static_url(path: str) -> str:
    version = hashlib.md5((APP_DIR / "static" / path).read_bytes()).hexdigest()[:10]
    return f"/static/{path}?v={version}"


templates.env.globals["static_url"] = static_url


def flag(code: str) -> str:
    if len(code) != 2 or not code.isalpha():
        return ""
    return "".join(chr(0x1F1E6 + ord(letter) - ord("A")) for letter in code.upper())


templates.env.filters["flag"] = flag
