"""The agent: preventive check, consent recording, baseline scan and the counts-only summary."""
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import delete, func, insert, select

from . import rules
from .config import Config, TableMap
from .ledger import Ledger, decisions, snapshot
from .source import Source, pii_kind


class Refused(ValueError):
    pass


class Agent:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.source = Source(cfg.source_url)
        self.ledger = Ledger(cfg.consent_url, cfg.secret)
        self._tables = {}

    def init(self) -> None:
        self.ledger.init()
        for p in self.cfg.purposes.values():
            if p.basis == "consent":
                for language in p.notices:
                    self.ledger.publish_notice(p.code, p.notice(language))
        for t in self.cfg.tables.values():  # fail now, not on the first write
            columns = self._table(t).c.keys()
            wanted = (t.person_key, t.dob_column, t.consent_flag, t.created_column)
            missing = [c for c in wanted if c and c not in columns]
            if missing:
                raise ValueError(f"table {t.name}: no such column(s) {missing}")
        with self.ledger.engine.connect() as conn:
            fresh = conn.execute(select(func.count()).select_from(snapshot)).scalar() == 0
        if fresh:
            self.accept_schema()

    def _table(self, t: TableMap):
        if t.name not in self._tables:
            self._tables[t.name] = self.source.table(t.name)
        return self._tables[t.name]

    def _consent_purposes(self, t: TableMap) -> list[str]:
        return [p for p in t.purposes if self.cfg.purposes[p].basis == "consent"]

    def record_consent(self, ref: str, purpose: str, action: str = "granted", dob=None,
                       guardian_ref: str | None = None, guardian_proof: str | None = None,
                       channel: str = "api", actor: str = "api", language: str = "en") -> None:
        p = self.cfg.purposes.get(purpose)
        if not p or p.basis != "consent":
            raise Refused("unknown purpose, or it does not rest on consent")
        if action not in ("granted", "withdrawn"):
            raise Refused("action must be granted or withdrawn")
        if not ref.strip():
            raise Refused("person reference is empty")
        person = self.ledger.hash(ref)
        born = rules.as_date(dob or None)
        if dob and not born:
            raise Refused("dob must be YYYY-MM-DD")
        if action == "withdrawn":
            if purpose not in self.ledger.latest(person).get(person, {}):
                raise Refused("there is no consent to withdraw")
        elif born and rules.is_child(born) and not (guardian_ref and guardian_proof):
            raise Refused("under 18: a guardian and the proof that was checked are required")
        both = bool(guardian_ref and guardian_proof)
        self.ledger.record(
            person=person, purpose=purpose, action=action, channel=channel, actor=actor,
            guardian=self.ledger.hash(guardian_ref) if both else None,
            guardian_proof=guardian_proof if both else None,
            notice_hash=self.ledger.publish_notice(purpose, p.notice(language)))

    def check(self, table: str, ref: str, dob=None, operation: str = "insert") -> dict:
        """Call before saving. allowed=False means the caller must not write the record."""
        t = self.cfg.tables.get(table)
        if not t:
            raise Refused("table is not mapped")
        if operation not in ("insert", "update"):
            raise Refused("operation must be insert or update")
        person = self.ledger.hash(ref)
        latest = self.ledger.latest(person).get(person, {})
        purposes = self._consent_purposes(t)
        born = rules.as_date(dob or None)
        if not ref.strip():
            reason = "no_consent"
        elif purposes and t.dob_column and not born:
            reason = "dob_required"
        else:
            reason = rules.gate(purposes, latest, bool(born) and rules.is_child(born))
        # Routine edits to records that already exist are not blocked, unless consent was withdrawn.
        # The claim "this is an update" is verified against their database.
        if (reason and reason != "withdrawn" and operation == "update"
                and self.source.has_person(self._table(t), t.person_key, ref)):
            outcome, reason = "allowed", "existing_record"
        elif not reason:
            outcome, reason = "allowed", "ok"
        else:
            outcome = "rejected" if t.mode == "enforce" else "would_reject"
        self.ledger.log(table, person, outcome, reason)
        return {"allowed": outcome != "rejected", "outcome": outcome, "reason": reason,
                "section": rules.SECTIONS.get(reason), "mode": t.mode}

    def records(self, table: str):
        """Baseline scan, record by record. The result never leaves the customer's server."""
        t = self.cfg.tables[table]
        columns = [c for c in (t.person_key, t.dob_column, t.consent_flag, t.created_column) if c]
        latest = self.ledger.latest()
        purposes = self._consent_purposes(t)
        cutoff = date.today() - timedelta(days=t.retention_days) if t.retention_days else None
        for row in self.source.rows(self._table(t), columns):
            ref = row[t.person_key]
            born = rules.as_date(row[t.dob_column]) if t.dob_column else None
            child = bool(born) and rules.is_child(born)
            created = rules.as_date(row[t.created_column]) if t.created_column else None
            seen = latest.get(self.ledger.hash(ref), {}) if ref is not None else {}
            yield {
                "ref": ref,
                "status": rules.status(purposes, seen, child,
                                       bool(t.consent_flag) and rules.is_yes(row[t.consent_flag])),
                "child": child,
                "age_unknown": bool(t.dob_column) and born is None,
                "past_retention": bool(cutoff and created and created < cutoff),
            }

    def drift(self) -> list[dict]:
        """Columns and tables added since the schema was last accepted."""
        with self.ledger.engine.connect() as conn:
            known = {(r.table_name, r.column_name) for r in conn.execute(select(snapshot))}
        return [{"table": t, "column": c, "pii": pii_kind(c)}
                for t, cols in self.source.schema().items() for c in cols if (t, c) not in known]

    def accept_schema(self) -> None:
        rows = [{"table_name": t, "column_name": c} for t, cols in self.source.schema().items() for c in cols]
        with self.ledger.engine.begin() as conn:
            conn.execute(delete(snapshot))
            if rows:
                conn.execute(insert(snapshot), rows)

    def discover(self) -> list[dict]:
        return [{"table": t, "column": c, "type": kind, "pii": pii_kind(c), "mapped": t in self.cfg.tables}
                for t, cols in self.source.schema().items() for c, kind in cols.items() if pii_kind(c)]

    def summary(self) -> dict:
        """Everything that is sent to the platform: names of tables and columns, and counts."""
        tables = []
        for name, t in self.cfg.tables.items():
            counts = Counter({s: 0 for s in rules.STATUSES})
            total = children = unknown = stale = 0
            for r in self.records(name):
                total += 1
                counts[r["status"]] += 1
                children += r["child"]
                unknown += r["age_unknown"]
                stale += r["past_retention"]
            tables.append({"table": name, "mode": t.mode, "records": total, "children": children,
                           "age_unknown": unknown, "past_retention": stale, "status": dict(counts)})
        with self.ledger.engine.connect() as conn:
            outcomes = dict(conn.execute(
                select(decisions.c.outcome, func.count()).group_by(decisions.c.outcome)).all())
        return {
            "tables": tables,
            "checks": {k: outcomes.get(k, 0) for k in ("allowed", "rejected", "would_reject")},
            "unmapped_pii": [{"table": d["table"], "column": d["column"], "pii": d["pii"]}
                             for d in self.discover() if not d["mapped"]],
            "new_columns": self.drift(),
        }
