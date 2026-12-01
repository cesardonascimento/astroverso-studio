from app.models import Account, AccountMetric

ACCOUNT = {"network": "tiktok", "name": "Cortes de ciência", "handle": "@ciencia", "markets": ["BR", "PT"],
           "notes": "nicho de ciência"}


def create(client, **changes) -> int:
    response = client.post("/accounts", data={**ACCOUNT, **changes}, follow_redirects=False)
    assert response.status_code == 303
    return int(response.headers["location"].rsplit("/", 1)[1])


def test_create_and_edit_account(client, session):
    account_id = create(client)
    account = session.get(Account, account_id)
    assert (account.network, account.handle, account.markets) == ("tiktok", "ciencia", ["BR", "PT"])

    client.post(f"/accounts/{account_id}", data={**ACCOUNT, "name": "Ciência DE", "markets": ["de"]})
    session.refresh(account)
    assert (account.name, account.markets) == ("Ciência DE", ["DE"])


def test_same_network_holds_several_accounts(client):
    create(client)
    create(client, name="Cortes de história", handle="historia")
    page = client.get("/accounts").text
    assert "Cortes de ciência" in page and "Cortes de história" in page


def test_unknown_network_market_or_empty_name_is_refused(client, session):
    assert client.post("/accounts", data={**ACCOUNT, "network": "orkut"}).status_code == 422
    assert client.post("/accounts", data={**ACCOUNT, "markets": ["XX"]}).status_code == 422
    assert client.post("/accounts", data={**ACCOUNT, "markets": []}).status_code == 422
    assert client.post("/accounts", data={**ACCOUNT, "name": " "}).status_code == 422
    assert session.query(Account).count() == 0


def test_metrics_keep_history_and_latest_shows_in_list(client, session):
    account_id = create(client)
    client.post(f"/accounts/{account_id}/metrics", data={"followers": "1.200", "views_30d": "35000"})
    client.post(f"/accounts/{account_id}/metrics", data={"followers": "10.500", "views_30d": ""})

    assert session.query(AccountMetric).count() == 2
    page = client.get("/accounts").text
    assert "10.500" in page

    refused = client.post(f"/accounts/{account_id}/metrics", data={"followers": "", "views_30d": "abc"})
    assert "use só números" in refused.text
    assert session.query(AccountMetric).count() == 2


def test_archived_account_leaves_list_but_keeps_page(client):
    account_id = create(client)
    client.post(f"/accounts/{account_id}/archive")
    assert "Cortes de ciência" not in client.get("/accounts").text
    assert "arquivada" in client.get(f"/accounts/{account_id}").text


def test_new_account_shows_every_network_with_its_setup_tutorial(client):
    page = client.get("/accounts/new").text
    for network in ("tiktok", "youtube", "instagram", "facebook", "kwai"):
        assert f'value="{network}"' in page and f"x-show=\"network === '{network}'\"" in page
    assert "Como preparar a conta no" in page and "Programa de Parcerias" in page and "<ol>" in page
