import re

from app.controllers.templates import flag


def test_icons_carry_the_class_on_the_svg(client):
    page = client.get("/generations").text
    assert '<svg class="nav-link-icon"' in page and "<span class=\"icon" not in page


def test_static_files_are_versioned(client):
    page = client.get("/login").text
    assert re.search(r'href="/static/css/studio\.css\?v=[0-9a-f]{10}"', page)
    assert re.search(r'src="/static/img/brand/horizontal\.png\?v=[0-9a-f]{10}"', page)
    assert '<svg class="icon me-1"' in page


def test_flag_turns_country_code_into_emoji():
    assert flag("BR") == "🇧🇷" and flag("de") == "🇩🇪" and flag("tiktok") == ""
