import os
from dataclasses import dataclass, field

import yaml

BASES = {"consent", "legitimate_use", "legal_obligation", "medical_emergency"}


# What a notice must say (DPDP Act s.5 and s.6(3), Rule 3). Each is written by the org, per language.
NOTICE_FIELDS = ("data", "purpose", "uses", "withdraw", "rights", "board", "contact")


def render_notice(fields: dict) -> str:
    """The exact text shown to a person, and the text whose hash is stored with their consent."""
    data = "\n".join(f"- {item}" for item in fields["data"])
    return "\n".join([data] + [str(fields[k]).strip() for k in NOTICE_FIELDS[1:]])


@dataclass
class Purpose:
    code: str
    basis: str
    notices: dict = field(default_factory=dict)  # {language code: {field: text}}

    def notice(self, language: str = "en") -> str:
        return render_notice(self.notices.get(language) or self.notices["en"])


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
    purposes = {c: Purpose(c, p["basis"], p.get("notices") or {}) for c, p in raw["purposes"].items()}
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
        if p.basis != "consent":
            continue
        if "en" not in p.notices:
            raise ValueError(f"purpose {p.code}: a consent purpose needs notices.en (see notice.template.yaml)")
        for language, fields in p.notices.items():
            for name in NOTICE_FIELDS:
                value = fields.get(name)
                if name == "data" and not isinstance(value, list):
                    raise ValueError(f"purpose {p.code}, {language} notice: data must be a list of items")
                text = " ".join(map(str, value)) if isinstance(value, list) else str(value or "")
                if not text.strip() or "<" in text:
                    raise ValueError(f"purpose {p.code}, {language} notice: fill in '{name}'")
    for t in cfg.tables.values():
        if t.mode not in ("monitor", "enforce"):
            raise ValueError(f"table {t.name}: mode must be monitor or enforce")
        if not t.purposes or set(t.purposes) - set(cfg.purposes):
            raise ValueError(f"table {t.name}: list at least one purpose, all defined under purposes")
