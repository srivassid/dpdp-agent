"""Needs TEST_PG. Creates and drops databases named t_registry and t_school_*."""
import io
import os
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
        for db in ("t_registry", "t_school_alpha", "t_school_beta"):
            c.execute(f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")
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
    assert "Sign in to see" in forged.get("/school").text
    store.reset("alpha")
    assert "Sign in to see" in client.get("/school").text  # old session ended
    for _ in range(10):
        assert sign_in(app, "beta", "nope")[1].status_code == 401
    assert sign_in(app, "beta", setup[3][0])[1].status_code == 401  # locked


def test_home_links_to_sign_in_and_offers_the_agent(setup):
    client = TestClient(setup[1])
    home = client.get("/").text
    assert "href=/login" in home and "Alpha School" not in home
    z = zipfile.ZipFile(io.BytesIO(client.get("/download/dpdp-agent.zip").content))
    names = z.namelist()
    assert "dpdp-agent/dpdpagent/cli.py" in names and "dpdp-agent/README.md" in names
    assert not [n for n in names if "platform" in n or "secret" in n or ".env" in n or "seed" in n]
