"""Needs TEST_PG. Creates and drops databases named t_registry and t_school_*."""
import io
import os
import re
import zipfile

import psycopg
import pytest
from fastapi.testclient import TestClient

from dpdpplatform.app import create_app
from dpdpplatform.store import Store


@pytest.fixture
def setup():
    base = os.environ.get("TEST_PG")
    if not base:
        pytest.skip("TEST_PG not set")
    base = base.replace("postgresql+psycopg", "postgresql")
    with psycopg.connect(base + "/postgres", autocommit=True) as c:
        old = c.execute("SELECT datname FROM pg_database WHERE datname LIKE 't\\_school\\_%' OR datname = 't_registry'")
        for (db,) in old.fetchall():
            c.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
        c.execute("CREATE DATABASE t_registry")
    store = Store(base + "/t_registry", prefix="t_school_")
    store.init()
    app = create_app(store, "x" * 32, secure_cookie=False)
    return store, app, store.add_customer("alpha", "Alpha School"), store.add_customer("beta", "Beta School")


def report(records):
    status = dict(consent_recorded=0, partial=0, other_basis=0, no_evidence=records, withdrawn=0)
    return {"tables": [{"table": "students", "mode": "monitor", "records": records, "children": 0,
                        "age_unknown": 0, "past_retention": 0, "status": status}],
            "checks": {"allowed": 0, "rejected": 0, "would_reject": 0},
            "unmapped_pii": [{"table": "staff", "column": "<script>x</script>", "pii": "name"}],
            "new_columns": []}


def send(app, token, body):
    return TestClient(app).post("/v1/reports", json=body, headers={"Authorization": f"Bearer {token}"})


def sign_in(app, slug, password):
    client = TestClient(app)
    return client, client.post("/login", data={"slug": slug, "password": password})


def test_each_customer_sees_only_their_own_school(setup):
    _, app, (alpha_pw, alpha_token), (beta_pw, beta_token) = setup
    assert send(app, alpha_token, report(111)).status_code == 200
    assert send(app, beta_token, report(222)).status_code == 200
    alpha, page = sign_in(app, "alpha", alpha_pw)
    assert "Alpha School" in page.text and "111" in page.text
    assert "Beta School" not in page.text and "222" not in page.text
    assert "<script>x" not in page.text
    assert "222" in sign_in(app, "beta", beta_pw)[1].text


def test_refuses_extra_fields_and_bad_tokens(setup):
    _, app, (_, token), _ = setup
    assert send(app, "wrong", report(1)).status_code == 401
    assert send(app, token, report(1) | {"student_names": ["x"]}).status_code == 422


def test_login_lockout_forged_cookie_and_reset(setup):
    store, app, (password, _), _ = setup
    client, page = sign_in(app, "alpha", password)
    assert "Alpha School" in page.text
    forged = TestClient(app, cookies={"session": "beta|9999999999|" + "0" * 64})
    assert "Sign in to see" in forged.get("/org").text
    store.reset("alpha")
    assert "Sign in to see" in client.get("/org").text  # old session ended
    for _ in range(10):
        assert sign_in(app, "beta", "nope")[1].status_code == 401
    assert sign_in(app, "beta", setup[3][0])[1].status_code == 401  # locked


def test_home_links_to_sign_in_and_offers_the_agent(setup):
    client = TestClient(setup[1])
    home = client.get("/").text
    assert "href=/login" in home and "href=/privacy" in home and "href=/docs" in home and "Alpha School" not in home
    z = zipfile.ZipFile(io.BytesIO(client.get("/download/dpdp-agent.zip").content))
    names = z.namelist()
    assert "Privacy notice" in client.get("/privacy").text
    docs = client.get("/docs").text
    assert "href=/download/dpdp-agent.zip" in docs and "<h2>Set up</h2>" in docs and "<pre><code>" in docs
    assert "```" not in docs and "**" not in docs.split("</style>")[1]
    assert "dpdp-agent/notice.template.yaml" in names
    assert "dpdp-agent/dpdpagent/cli.py" in names and "dpdp-agent/README.md" in names
    assert not [n for n in names if "platform" in n or "secret" in n or ".env" in n or "seed" in n]


def register(app, slug, **extra):
    data = {"name": "New Org", "city": "Pune", "email": "a@example.invalid", "slug": slug,
            "password": "a-long-password"} | extra
    client = TestClient(app)
    return client, client.post("/register", data=data)


def test_org_registers_itself_and_can_replace_its_token(setup):
    store, app, _, _ = setup
    client, r = register(app, "gamma")
    assert r.status_code == 200 and "Your org is registered" in r.text
    token = re.search(r"dpdp_[A-Za-z0-9_-]+", r.text).group()
    assert "New Org" in client.get("/org").text  # signed in straight away
    assert send(app, token, report(5)).status_code == 200
    assert client.post("/org/token", data={"password": "wrong"}).status_code == 401
    new = re.search(r"dpdp_[A-Za-z0-9_-]+",
                    client.post("/org/token", data={"password": "a-long-password"}).text).group()
    assert send(app, token, report(5)).status_code == 401 and send(app, new, report(5)).status_code == 200
    assert "New Org" in sign_in(app, "gamma", "a-long-password")[1].text


def test_registration_refuses_bad_input_and_limits_signups(setup):
    store, app, _, _ = setup
    assert "taken" in register(app, "alpha")[1].text
    for bad in ({"slug": "A B"}, {"password": "short"}, {"email": "no"}, {"website": "spam"}, {"name": ""}):
        assert register(app, **{"slug": "delta", **bad})[1].status_code == 400
    assert "<script>" not in register(app, "delta", name="<script>", email="bad")[1].text
    for slug in ("one", "two", "three"):
        assert register(app, slug)[1].status_code == 200
    assert "Too many registrations" in register(app, "four")[1].text
    store.max_orgs = len(store.list_customers())
    with store.connect() as c:
        c.execute("DELETE FROM signups")
    assert "full" in register(app, "four")[1].text
    store.delete_customer("one")
    assert "one" not in [row[0] for row in store.list_customers()]
    assert register(app, "one")[1].status_code == 200
