"""End to end against real servers. Set TEST_PG and/or TEST_MYSQL to an admin URL without a database."""
import os
import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).parent.parent))
from demo.seed import seed
from dpdpagent.api import create_app
from dpdpagent.config import Config, Purpose, TableMap, validate
from dpdpagent.core import Agent

KEY = "test-key-0123456789"
NOTICE = {"data": ["Name"], "purpose": "To admit.", "uses": "Classes.", "withdraw": "At the office.",
          "rights": "Write to us.", "board": "The Board.", "contact": "Office."}
AUTH = {"Authorization": f"Bearer {KEY}"}
CHILD_DOB = f"{date.today().year - 10}-01-01"


@pytest.fixture(params=["TEST_PG", "TEST_MYSQL"])
def agent(request):
    base = os.environ.get(request.param)
    if not base:
        pytest.skip(f"{request.param} not set")
    postgres = request.param == "TEST_PG"
    admin = create_engine(base + ("/postgres" if postgres else "/"), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        for db in ("school", "consent"):
            c.execute(text(f"DROP DATABASE IF EXISTS {db}" + (" WITH (FORCE)" if postgres else "")))
            c.execute(text(f"CREATE DATABASE {db}"))
    seed(f"{base}/school")
    cfg = Config(
        f"{base}/school", f"{base}/consent", "s" * 32, KEY,
        {"admission": Purpose("admission", "consent", {"en": NOTICE, "hi": NOTICE | {"purpose": "uddeshya"}})},
        {"students": TableMap("students", "admission_no", ["admission"], "enforce", "dob",
                              "photo_consent", "created_at", 2555)})
    a = Agent(cfg)
    a.init()
    a.init()  # safe to run again
    a.password = a.ledger.set_staff("desk")
    yield a
    a.source.engine.dispose()
    a.ledger.engine.dispose()
    admin.dispose()


def check(client, ref, dob=CHILD_DOB, **extra):
    r = client.post("/v1/check", headers=AUTH, json={"table": "students", "person_ref": ref, "dob": dob, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def grant(client, ref, **extra):
    return client.post("/v1/consents", headers=AUTH,
                       json={"person_ref": ref, "purpose": "admission", "dob": CHILD_DOB, **extra})


def test_blocks_until_consent_is_recorded(agent):
    client = TestClient(create_app(agent))
    assert check(client, "N100") == {"allowed": False, "outcome": "rejected", "reason": "no_consent",
                                     "section": "s.6 consent", "mode": "enforce"}
    assert grant(client, "N100").status_code == 422  # child without a guardian
    assert grant(client, "N100", guardian_ref="0000000000", guardian_proof="ID seen").status_code == 200
    assert check(client, "N100")["allowed"]
    assert check(client, " n100 ")["allowed"]  # same person, different typing
    assert grant(client, "N100", action="withdrawn").status_code == 200
    assert check(client, "N100")["reason"] == "withdrawn"
    assert check(client, "N100", operation="update")["allowed"] is False


def test_child_consent_given_as_adult_is_not_enough(agent):
    client = TestClient(create_app(agent))
    assert grant(client, "N101", dob="1990-01-01").status_code == 200
    assert check(client, "N101")["reason"] == "guardian_required"
    assert check(client, "N101", dob=None)["reason"] == "dob_required"


def test_existing_records_can_be_edited_but_new_ones_cannot_pose_as_edits(agent):
    client = TestClient(create_app(agent))
    assert check(client, "A002", operation="update")["reason"] == "existing_record"
    assert check(client, "N102", operation="update")["allowed"] is False


def test_monitor_mode_allows_and_logs(agent):
    agent.cfg.tables["students"].mode = "monitor"
    r = check(TestClient(create_app(agent)), "N103")
    assert r["allowed"] and r["outcome"] == "would_reject"
    assert agent.summary()["checks"]["would_reject"] == 1


def test_needs_the_key(agent):
    client = TestClient(create_app(agent))
    assert client.post("/v1/check", json={"table": "students", "person_ref": "x"}).status_code == 401
    assert client.get("/records/students").status_code == 401
    assert client.get("/records/students", auth=("desk", KEY)).status_code == 401  # API key is not a login
    assert client.get("/records/students", headers=AUTH).status_code == 401


def test_screen_and_local_record_list(agent):
    client = TestClient(create_app(agent))
    desk = ("desk", agent.password)
    r = client.post("/consent", auth=desk, data={
        "person_ref": "A001", "dob": CHILD_DOB, "purpose": "admission",
        "guardian_ref": "0000000000", "guardian_proof": "ID seen"})
    assert "Saved: admission." in r.text
    assert "consent_recorded" in client.get("/records/students", auth=desk).text
    # withdrawing needs only the number and the tick
    r = client.post("/consent", auth=desk, data={"person_ref": "A001", "purpose": "admission",
                                                 "action": "withdrawn", "language": "hi"})
    assert "Withdrawn: admission." in r.text and "uddeshya" in r.text
    assert "withdrawn" in client.get("/records/students", auth=desk).text
    with agent.ledger.engine.connect() as c:
        rows = c.execute(text("SELECT actor, action FROM consent_events ORDER BY id")).all()
    assert [tuple(r) for r in rows] == [("desk", "granted"), ("desk", "withdrawn")]
    assert agent.ledger.remove_staff("desk")
    assert client.get("/consent", auth=desk).status_code == 401


def test_baseline_drift_and_read_only(agent):
    students = agent.summary()["tables"][0]
    assert students["records"] == 4 and students["children"] == 2
    assert students["age_unknown"] == 1 and students["past_retention"] == 1
    assert students["status"]["partial"] == 1 and students["status"]["no_evidence"] == 3
    with pytest.raises(Exception, match="(?i)read.only"):
        with agent.source.engine.begin() as c:
            c.execute(text("DELETE FROM students"))
    admin = create_engine(agent.cfg.source_url)
    with admin.begin() as c:
        c.execute(text("ALTER TABLE students ADD blood_group VARCHAR(4)"))
    admin.dispose()
    assert agent.drift() == [{"table": "students", "column": "blood_group", "pii": "health"}]


def test_consent_history_cannot_be_edited(agent):
    grant(TestClient(create_app(agent)), "N104", dob="1990-01-01")
    for sql in ("UPDATE consent_events SET action='withdrawn'", "DELETE FROM consent_events"):
        with pytest.raises(Exception, match="append-only"):
            with agent.ledger.engine.begin() as c:
                c.execute(text(sql))


def test_unfilled_notice_is_refused():
    base = dict(source_url="a", consent_url="b", secret="s" * 32, api_key=KEY)
    for notices in ({}, {"en": NOTICE | {"board": ""}}, {"en": NOTICE | {"contact": "<name>"}},
                    {"en": NOTICE | {"data": "Name"}}, {"hi": NOTICE}):
        with pytest.raises(ValueError):
            validate(Config(**base, purposes={"p": Purpose("p", "consent", notices)}))
    validate(Config(**base, purposes={"p": Purpose("p", "consent", {"en": NOTICE})}))
