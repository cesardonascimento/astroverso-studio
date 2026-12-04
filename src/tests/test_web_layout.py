import re

from app.controllers.templates import flag


def test_icons_carry_the_class_on_the_svg(client):
    page = client.get("/generations").text
    assert '<svg class="nav-link-icon"' in page and "<span class=\"icon" not in page


def test_static_files_are_versioned(client):
    page = client.get("/login").text
    assert re.search(r'href="/static/css/studio\.css\?v=[0-9a-f]{10}"', page)
    assert re.search(r'src="/static/img/brand/studio\.png\?v=[0-9a-f]{10}"', page)
    assert '<svg class="icon me-1"' in page


def test_flag_turns_country_code_into_emoji():
    assert flag("BR") == "🇧🇷" and flag("de") == "🇩🇪" and flag("tiktok") == ""


def test_top_menu_and_user_menu(client):
    page = client.get("/generations/new").text
    menu = page[page.index('id="menu"'):page.index("</ul>", page.index('id="menu"'))]
    labels = re.findall(r'<span class="nav-link-title">([^<]+)</span>', menu)
    assert labels == ["Dashboard", "Gerações", "Thumbs", "Fila", "Estudos", "Crescimento", "Contas", "Estratégias", "Acervo", "Voz"]
    assert re.search(r'<li class="nav-item active">\s*<a class="nav-link" href="/generations">', page)
    user_menu = page[page.index('class="dropdown-menu dropdown-menu-end'):page.index('id="menu"')]
    assert "Astroverso Studio" in user_menu and 'hx-get="/costs/month"' in user_menu
    assert '<option value="light">Claro</option>' in user_menu and '<option value="dark">Escuro</option>' in user_menu
    assert 'href="/settings"' in user_menu and "Sair" in user_menu
    assert "navbar-vertical" not in page and "Nova geração" not in menu


def test_every_page_has_a_subtitle(client):
    from app.config import APP_DIR

    pages = [path for path in (APP_DIR / "views").rglob("*.html") if 'extends "layout.html"' in path.read_text()]
    missing = [path.name for path in pages
               if not re.search(r"\{% block subtitle %\}.+?\{% endblock %\}", path.read_text())]
    assert pages and missing == []
    page = client.get("/growth").text
    assert re.search(r'<div class="page-subtitle">\S', page)


def test_dashboard_is_the_home_page(client):
    page = client.get("/").text
    assert "Dashboard" in page and "/costs/summary" in page
    assert re.search(r'<li class="nav-item active">\s*<a class="nav-link" href="/">', page)


def test_every_page_has_a_breadcrumb(client):
    from app.config import APP_DIR

    pages = [path for path in (APP_DIR / "views").rglob("*.html") if 'extends "layout.html"' in path.read_text()]
    missing = [path.name for path in pages if "{{ breadcrumb(" not in path.read_text()]
    assert pages and missing == []
    page = client.get("/growth/new").text
    trail = page[page.index('class="breadcrumb'):page.index("</ol>")]
    assert '<a href="/">' in trail and '<a href="/growth">' in trail
    assert re.search(r'<li class="breadcrumb-item active" aria-current="page">Nova análise</li>', trail)
