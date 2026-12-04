from sqlalchemy import select

from app.config import settings
from app.lib.crypto import DecryptText, EncryptText
from app.models import Setting
from app.services.settings import ImportEnvironmentSettings, LoadStudioSettings, SaveStudioSettings


def stored(session, key: str) -> str:
    return session.scalars(select(Setting.value).where(Setting.key == key)).one()


def test_crypto_round_trip_and_wrong_key():
    token = EncryptText("chave-a").execute("segredo")
    assert token != "segredo"
    assert DecryptText("chave-a").execute(token) == "segredo"
    assert DecryptText("chave-b").execute(token) is None


def test_saves_secrets_encrypted_and_keeps_blank_secret(session):
    SaveStudioSettings(session).execute({"webdav_password": "senha-de-teste-9876", "cut_model": "claude-sonnet-5-5"})
    assert stored(session, "webdav_password") != "senha-de-teste-9876"
    assert stored(session, "cut_model") == "claude-sonnet-5-5"
    SaveStudioSettings(session).execute({"webdav_password": "", "cut_model": "claude-opus-5-5"})
    loaded = LoadStudioSettings(session).execute()
    assert (loaded.webdav_password, loaded.cut_model) == ("senha-de-teste-9876", "claude-opus-5-5")


def test_secret_from_another_secret_key_is_dropped(session):
    session.add(Setting(key="anthropic_api_key", value=EncryptText("outra-chave").execute("sk-velha")))
    session.flush()
    assert LoadStudioSettings(session).execute().anthropic_api_key == ""


def test_page_masks_secrets_and_saves(client, session):
    SaveStudioSettings(session).execute({"webdav_password": "senha-de-teste-9876"})
    session.commit()
    page = client.get("/settings").text
    assert "Chaves e contas" in page and "Esta máquina" in page
    assert "senha-de-teste-9876" not in page and "••••9876" in page
    assert settings().database_password not in page
    response = client.post("/settings", data={"study_web_searches": "5", "acervo_dir": "Material",
                                              "creator_country": "PT"}, follow_redirects=False)
    assert response.status_code == 303
    loaded = LoadStudioSettings(session).execute()
    assert (loaded.study_web_searches, loaded.acervo_dir, loaded.creator_country) == (5, "Material", "PT")
    assert loaded.webdav_password == "senha-de-teste-9876"


def test_invalid_value_shows_the_field(client, session):
    response = client.post("/settings", data={"study_web_searches": "muitas"})
    assert response.status_code == 422 and "Buscas na web por estudo" in response.text
    assert session.scalars(select(Setting)).all() == []


def test_import_copies_only_missing_values_from_environment(session, monkeypatch):
    SaveStudioSettings(session).execute({"cut_model": "claude-haiku-5-5"})
    session.execute(Setting.__table__.delete().where(Setting.key == "acervo_dir"))
    monkeypatch.setenv("CUT_MODEL", "claude-fable-5-2")
    monkeypatch.setenv("ACERVO_DIR", "Prontos")
    monkeypatch.setenv("WEBDAV_USER", "toBeModified")
    session.execute(Setting.__table__.delete().where(Setting.key == "webdav_user"))
    assert ImportEnvironmentSettings(session).execute() == ["acervo_dir"]
    loaded = LoadStudioSettings(session).execute()
    assert (loaded.cut_model, loaded.acervo_dir, loaded.webdav_user) == ("claude-haiku-5-5", "Prontos", "")


def test_central_shows_each_module_with_help_and_the_recommended_choice(client, monkeypatch):
    from app.lib.tools import Tool, ToolStatus

    whisper = ToolStatus(Tool("transcribe", "Transcrição", "http://transcribe:8000", True), online=True, ready=True,
                         engine="faster-whisper", model="large-v3", device="cuda", precision="float16",
                         reason="12000 MB de VRAM livres")
    monkeypatch.setattr("app.controllers.settings.tool_statuses", lambda: [whisper])
    page = client.get("/settings").text
    assert "Central de modelos e parâmetros" in page
    assert "faster-whisper · large-v3 em CUDA (float16) · 12000 MB de VRAM livres" in page
    assert "claude-haiku-5-5 · recomendado" in page and "Metade do preço do Opus" in page
    assert "Recomendado: 8." in page and 'data-bs-toggle="tooltip"' in page
    assert page.index("Central de modelos") < page.index("Salvar configurações")


def test_a_model_outside_the_catalog_is_refused(client):
    response = client.post("/settings", data={"cut_model": "gpt-qualquer"})
    assert response.status_code == 422 and "Cortes (trechos e roteiro)" in response.text
