"""Read-only access to the customer's existing database."""
import re

from sqlalchemy import MetaData, Table, create_engine, event, inspect, select

PII_NAMES = {
    "name": r"(^|_)(name|fname|lname|nm)($|_)",
    "phone": r"phone|mobile|contact_no|whatsapp",
    "email": r"e?mail",
    "government_id": r"aadhaar|aadhar|uidai|(^|_)pan($|_)|passport|voter",
    "birth_date": r"(^|_)dob($|_)|birth",
    "address": r"address|pincode|(^|_)city($|_)",
    "health": r"blood|diagnos|disab|medical|allerg|disease|prescription",
    "financial": r"account_no|ifsc|salary|income|upi",
    "caste_religion": r"caste|religion|category",
}


class Source:
    def __init__(self, url: str):
        self.engine = create_engine(url, pool_pre_ping=True)

        # Belt and braces: the database user should also have SELECT only.
        @event.listens_for(self.engine, "connect")
        def read_only(conn, _):
            cur = conn.cursor()
            sql = ("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"
                   if self.engine.dialect.name == "postgresql" else "SET SESSION TRANSACTION READ ONLY")
            cur.execute(sql)
            cur.close()
            conn.commit()

    def table(self, name: str) -> Table:
        return Table(name, MetaData(), autoload_with=self.engine)

    def schema(self) -> dict[str, dict[str, str]]:
        insp = inspect(self.engine)
        return {t: {c["name"]: str(c["type"]) for c in insp.get_columns(t)} for t in insp.get_table_names()}

    def rows(self, t: Table, columns: list[str]):
        query = select(*[t.c[c] for c in columns])
        with self.engine.connect().execution_options(stream_results=True) as conn:
            yield from conn.execute(query).mappings()

    def has_person(self, t: Table, key: str, ref: str) -> bool:
        with self.engine.connect() as conn:
            return conn.execute(select(t.c[key]).where(t.c[key] == ref).limit(1)).first() is not None


def pii_kind(column: str) -> str | None:
    """Guess from the column name only. A person confirms it in the mapping."""
    return next((kind for kind, rx in PII_NAMES.items() if re.search(rx, column.lower())), None)
