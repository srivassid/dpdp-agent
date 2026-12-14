"""One database per customer, plus a registry that says which login opens which database."""
import hashlib
import hmac
import re
import secrets

import psycopg
from psycopg.types.json import Jsonb

LOCK_AFTER, LOCK_MINUTES = 10, 15


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def password_matches(password: str, stored: str) -> bool:
    return hmac.compare_digest(hash_password(password, bytes.fromhex(stored.split(":")[0])), stored)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, url: str, prefix: str = "school_"):
        self.url, self.prefix = url, prefix

    def connect(self, dbname: str | None = None):
        extra = {"dbname": dbname} if dbname else {}
        return psycopg.connect(self.url, prepare_threshold=None, connect_timeout=10, **extra)

    def init(self) -> None:
        with self.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS customers (
                slug text PRIMARY KEY, dbname text UNIQUE NOT NULL, password_hash text NOT NULL,
                token_hash text UNIQUE NOT NULL, created_at timestamptz NOT NULL DEFAULT now())""")
            c.execute("CREATE TABLE IF NOT EXISTS login_failures "
                      "(slug text NOT NULL, at timestamptz NOT NULL DEFAULT now())")

    def add_customer(self, slug: str, name: str, city: str = "") -> tuple[str, str]:
        """Creates that customer's database. Returns (password, agent token), shown once."""
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,40}", slug):
            raise ValueError("login name: 3-41 characters, lower-case letters, digits and hyphens")
        dbname = self.prefix + slug.replace("-", "_")
        password, token = secrets.token_urlsafe(12), "dpdp_" + secrets.token_urlsafe(32)
        with self.connect() as c:
            if c.execute("SELECT 1 FROM customers WHERE slug = %s", [slug]).fetchone():
                raise ValueError(f"{slug} already exists")
        with psycopg.connect(self.url, autocommit=True) as c:  # CREATE DATABASE cannot run in a transaction
            c.execute(f'CREATE DATABASE "{dbname}"')
        with self.connect(dbname) as c:
            c.execute("CREATE TABLE school (name text NOT NULL, city text NOT NULL)")
            c.execute("INSERT INTO school VALUES (%s, %s)", [name, city])
            c.execute("CREATE TABLE reports (id serial PRIMARY KEY, "
                      "at timestamptz NOT NULL DEFAULT now(), body jsonb NOT NULL)")
        with self.connect() as c:
            c.execute("INSERT INTO customers (slug, dbname, password_hash, token_hash) VALUES (%s,%s,%s,%s)",
                      [slug, dbname, hash_password(password), token_hash(token)])
        return password, token

    def reset(self, slug: str) -> tuple[str, str]:
        password, token = secrets.token_urlsafe(12), "dpdp_" + secrets.token_urlsafe(32)
        with self.connect() as c:
            done = c.execute("UPDATE customers SET password_hash = %s, token_hash = %s WHERE slug = %s",
                             [hash_password(password), token_hash(token), slug]).rowcount
        if not done:
            raise ValueError(f"no customer {slug}")
        return password, token

    def login(self, slug: str, password: str) -> str | None:
        """None if refused, otherwise the stored password hash (sessions are tied to it)."""
        slug = slug[:64]
        with self.connect() as c:
            recent = c.execute("SELECT count(*) FROM login_failures WHERE slug = %s "
                               "AND at > now() - make_interval(mins => %s)", [slug, LOCK_MINUTES]).fetchone()[0]
            if recent >= LOCK_AFTER:
                return None
            row = c.execute("SELECT password_hash FROM customers WHERE slug = %s", [slug]).fetchone()
            if row and password_matches(password, row[0]):
                return row[0]
            c.execute("INSERT INTO login_failures (slug) VALUES (%s)", [slug])
        return None

    def customer(self, slug: str) -> tuple[str, str] | None:
        with self.connect() as c:
            return c.execute("SELECT dbname, password_hash FROM customers WHERE slug = %s", [slug]).fetchone()

    def by_token(self, token: str) -> str | None:
        with self.connect() as c:
            row = c.execute("SELECT dbname FROM customers WHERE token_hash = %s", [token_hash(token)]).fetchone()
        return row[0] if row else None

    def save_report(self, dbname: str, body: dict) -> None:
        with self.connect(dbname) as c:
            c.execute("INSERT INTO reports (body) VALUES (%s)", [Jsonb(body)])
            c.execute("DELETE FROM reports WHERE id NOT IN (SELECT id FROM reports ORDER BY id DESC LIMIT 400)")

    def school(self, dbname: str):
        """(name, city, reports newest first as (time, body))"""
        with self.connect(dbname) as c:
            name, city = c.execute("SELECT name, city FROM school").fetchone()
            reports = c.execute("SELECT at, body FROM reports ORDER BY id DESC LIMIT 30").fetchall()
        return name, city, reports
