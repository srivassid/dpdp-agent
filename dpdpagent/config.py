import os
from dataclasses import dataclass, field

import yaml

BASES = {"consent", "legitimate_use", "legal_obligation", "medical_emergency"}


@dataclass
class Purpose:
    code: str
    basis: str
    notice: str


@dataclass
class TableMap:
    name: str
    person_key: str
    purposes: list[str]
    mode: str = "monitor"            # monitor: log only. enforce: reject.
    dob_column: str | None = None
    consent_flag: str | None = None  # a yes/no column already in their table
    created_column: str | None = None
    retention_days: int | None = None


@dataclass
class Config:
    source_url: str   # their database, only ever read
    consent_url: str  # the new database the agent owns
    secret: str       # hashes person keys before they reach the consent database
    api_key: str
    purposes: dict[str, Purpose] = field(default_factory=dict)
    tables: dict[str, TableMap] = field(default_factory=dict)


def load(path: str) -> Config:
    with open(path) as f:
        raw = yaml.safe_load(os.path.expandvars(f.read()))
    purposes = {c: Purpose(c, p["basis"], p.get("notice", "")) for c, p in raw["purposes"].items()}
    tables = {n: TableMap(name=n, **t) for n, t in raw["tables"].items()}
    cfg = Config(raw["source_url"], raw["consent_url"], raw["secret"], raw["api_key"], purposes, tables)
    validate(cfg)
    return cfg


def validate(cfg: Config) -> None:
    for name, value in (("secret", cfg.secret), ("api_key", cfg.api_key)):
        if len(value) < 16 or value.startswith("$"):
            raise ValueError(f"{name} must be at least 16 characters; is the environment variable set?")
    if cfg.source_url == cfg.consent_url:
        raise ValueError("consent_url must be a separate database from source_url")
    for p in cfg.purposes.values():
        if p.basis not in BASES:
            raise ValueError(f"purpose {p.code}: basis must be one of {sorted(BASES)}")
        if p.basis == "consent" and not p.notice.strip():
            raise ValueError(f"purpose {p.code}: a consent purpose needs a notice")
    for t in cfg.tables.values():
        if t.mode not in ("monitor", "enforce"):
            raise ValueError(f"table {t.name}: mode must be monitor or enforce")
        if not t.purposes or set(t.purposes) - set(cfg.purposes):
            raise ValueError(f"table {t.name}: list at least one purpose, all defined under purposes")
