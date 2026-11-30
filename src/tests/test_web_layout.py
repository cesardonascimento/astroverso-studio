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


def test_sidebar_groups_the_menu_and_holds_the_month_spend(client):
    page = client.get("/growth").text
    assert '<aside class="navbar navbar-vertical' in page
    for section in ("Produção", "Mercado", "Conteúdo"):
        assert f'<li class="sidebar-section">{section}</li>' in page
    assert re.search(r'<li class="nav-item active">\s*<a class="nav-link" href="/growth">', page)
    assert 'hx-get="/costs/month"' in page and "status-bar" not in page
    assert page.index('hx-get="/costs/month"') < page.index("sidebar-section")
    footer = page[page.index('class="sidebar-footer"'):]
    assert 'href="/settings"' in footer and '<span class="nav-link-title">Sair</span>' in footer
    assert "sidebar-profile" in footer and "Tema claro/escuro" in footer
