"""The new consent database. It holds hashed person keys, never names or contact details."""
import hashlib
import hmac
from datetime import datetime, timezone

from sqlalchemy import (Column, DateTime, Integer, MetaData, String, Table, Text, UniqueConstraint,
                        create_engine, insert, select, text)

meta = MetaData()
events = Table(
    "consent_events", meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("person", String(64), nullable=False, index=True),
    Column("purpose", String(64), nullable=False),
    Column("action", String(16), nullable=False),          # granted | withdrawn
    Column("guardian", String(64)),                        # hashed
    Column("guardian_proof", String(200)),
    Column("notice_hash", String(64)),
    Column("channel", String(32), nullable=False),
    Column("at", DateTime, nullable=False),
)
notices = Table(
    "notices", meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("purpose", String(64), nullable=False),
    Column("hash", String(64), nullable=False),
    Column("body", Text, nullable=False),
    UniqueConstraint("purpose", "hash"),
)
decisions = Table(
    "decisions", meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("table_name", String(128), nullable=False),
    Column("person", String(64), nullable=False),
    Column("outcome", String(16), nullable=False),         # allowed | rejected | would_reject
    Column("reason", String(64), nullable=False),
    Column("at", DateTime, nullable=False),
)
snapshot = Table(
    "schema_snapshot", meta,
    Column("table_name", String(128), primary_key=True),
    Column("column_name", String(128), primary_key=True),
)
APPEND_ONLY = ("consent_events", "notices", "decisions")


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Ledger:
    def __init__(self, url: str, secret: str):
        self.engine = create_engine(url, pool_pre_ping=True)
        self.secret = secret.encode()

    def hash(self, ref) -> str:
        return hmac.new(self.secret, str(ref).strip().lower().encode(), hashlib.sha256).hexdigest()

    def init(self) -> None:
        meta.create_all(self.engine)
        postgres = self.engine.dialect.name == "postgresql"
        with self.engine.begin() as conn:
            if postgres:
                conn.execute(text(
                    "CREATE OR REPLACE FUNCTION dpdp_append_only() RETURNS trigger LANGUAGE plpgsql AS "
                    "$$ BEGIN RAISE EXCEPTION 'append-only table'; END $$"))
            for table in APPEND_ONLY:
                if postgres:
                    conn.execute(text(
                        f"CREATE OR REPLACE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE OR TRUNCATE "
                        f"ON {table} FOR EACH STATEMENT EXECUTE FUNCTION dpdp_append_only()"))
                    continue
                for op in ("update", "delete"):
                    conn.execute(text(f"DROP TRIGGER IF EXISTS {table}_no_{op}"))
                    conn.execute(text(
                        f"CREATE TRIGGER {table}_no_{op} BEFORE {op.upper()} ON {table} FOR EACH ROW "
                        "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'append-only table'"))

    def publish_notice(self, purpose: str, body: str) -> str:
        digest = hashlib.sha256(body.encode()).hexdigest()
        with self.engine.begin() as conn:
            found = conn.execute(select(notices.c.id).where(
                notices.c.purpose == purpose, notices.c.hash == digest)).first()
            if not found:
                conn.execute(insert(notices).values(purpose=purpose, hash=digest, body=body))
        return digest

    def record(self, **values) -> None:
        with self.engine.begin() as conn:
            conn.execute(insert(events).values(at=now(), **values))

    def latest(self, person: str | None = None) -> dict[str, dict[str, dict]]:
        """{person_hash: {purpose: latest event}}"""
        query = select(events).order_by(events.c.id)
        if person:
            query = query.where(events.c.person == person)
        out: dict = {}
        with self.engine.connect() as conn:
            for row in conn.execute(query).mappings():
                out.setdefault(row["person"], {})[row["purpose"]] = dict(row)
        return out

    def log(self, table: str, person: str, outcome: str, reason: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(insert(decisions).values(
                table_name=table, person=person, outcome=outcome, reason=reason, at=now()))
