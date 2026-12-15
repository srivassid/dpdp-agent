"""One database per customer, plus a registry that says which login opens which database."""
import hashlib
import hmac
import re
import secrets

import psycopg
from psycopg.types.json import Jsonb

LOCK_AFTER, LOCK_MINUTES = 10, 15
PER_NETWORK, PER_DAY, MIN_PASSWORD = 3, 30, 12


class Refused(ValueError):
    """The message is safe to show to the person registering."""


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def password_matches(password: str, stored: str) -> bool:
    return hmac.compare_digest(hash_password(password, bytes.fromhex(stored.split(":")[0])), stored)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, url: str, prefix: str = "school_", admin_url: str | None = None, max_orgs: int = 40):
        self.url, self.prefix, self.max_orgs = url, prefix, max_orgs
        self.admin_url = admin_url or url  # CREATE DATABASE needs a direct connection, not a pooler

    def connect(self, dbname: str | None = None):
        extra = {"dbname": dbname} if dbname else {}
        return psycopg.connect(self.url, prepare_threshold=None, connect_timeout=10, **extra)

    def init(self) -> None:
        with self.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS customers (
                slug text PRIMARY KEY, dbname text UNIQUE NOT NULL, password_hash text NOT NULL,
                token_hash text UNIQUE NOT NULL, created_at timestamptz NOT NULL DEFAULT now())""")
            c.execute("ALTER TABLE customers ADD COLUMN IF NOT EXISTS email text NOT NULL DEFAULT ''")
            c.execute("CREATE TABLE IF NOT EXISTS signups "
                      "(network text NOT NULL, at timestamptz NOT NULL DEFAULT now())")
            c.execute("CREATE TABLE IF NOT EXISTS login_failures "
                      "(slug text NOT NULL, at timestamptz NOT NULL DEFAULT now())")

    def add_customer(self, slug: str, name: str, city: str = "", email: str = "",
                     password: str | None = None, network: str | None = None) -> tuple[str, str]:
        """Creates that customer's database. Returns (password, agent token).

        network is set for public registration, which is rate limited and capped."""
        name, city, email = name.strip(), city.strip(), email.strip()
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,40}", slug):
            raise Refused("Login name: 3 to 41 characters, lower-case letters, digits and hyphens, "
                          "starting with a letter.")
        if not 2 <= len(name) <= 120 or len(city) > 80:
            raise Refused("Enter your org's name (up to 120 characters).")
        if password is not None and not MIN_PASSWORD <= len(password) <= 200:
            raise Refused(f"Password: at least {MIN_PASSWORD} characters.")
        dbname = self.prefix + slug.replace("-", "_")
        password = password or secrets.token_urlsafe(12)
        token = "dpdp_" + secrets.token_urlsafe(32)
        with self.connect() as c:  # one transaction: the limits hold even for simultaneous requests
            c.execute("SELECT pg_advisory_xact_lock(724201)")
            if network is not None:
                c.execute("DELETE FROM signups WHERE at < now() - interval '1 day'")
                mine, everyone = c.execute("SELECT count(*) FILTER (WHERE network = %s), count(*) FROM signups",
                                           [network]).fetchone()
                if mine >= PER_NETWORK or everyone >= PER_DAY:
                    raise Refused("Too many registrations today. Try again tomorrow.")
                if c.execute("SELECT count(*) FROM customers").fetchone()[0] >= self.max_orgs:
                    raise Refused("Registration is full at the moment.")
            if c.execute("SELECT 1 FROM customers WHERE slug = %s", [slug]).fetchone():
                raise Refused("That login name is taken. Choose another.")
            c.execute("INSERT INTO customers (slug, dbname, password_hash, token_hash, email) VALUES (%s,%s,%s,%s,%s)",
                      [slug, dbname, hash_password(password), token_hash(token), email])
            if network is not None:
                c.execute("INSERT INTO signups (network) VALUES (%s)", [network])
        try:
            with psycopg.connect(self.admin_url, autocommit=True) as c:  # cannot run in a transaction
                c.execute(f'CREATE DATABASE "{dbname}"')
            with self.connect(dbname) as c:
                c.execute("CREATE TABLE school (name text NOT NULL, city text NOT NULL)")
                c.execute("INSERT INTO school VALUES (%s, %s)", [name, city])
                c.execute("CREATE TABLE reports (id serial PRIMARY KEY, "
                          "at timestamptz NOT NULL DEFAULT now(), body jsonb NOT NULL)")
        except Exception:
            with self.connect() as c:  # free the name; an existing database is left alone
                c.execute("DELETE FROM customers WHERE slug = %s", [slug])
            raise
        return password, token

    def new_token(self, slug: str, password: str) -> str | None:
        """For a signed-in org that has lost its token. Asks for the password again."""
        if not self.login(slug, password):
            return None
        token = "dpdp_" + secrets.token_urlsafe(32)
        with self.connect() as c:
            c.execute("UPDATE customers SET token_hash = %s WHERE slug = %s", [token_hash(token), slug])
        return token

    def list_customers(self):
        with self.connect() as c:
            return c.execute("SELECT slug, email, created_at FROM customers ORDER BY created_at").fetchall()

    def delete_customer(self, slug: str) -> None:
        row = self.customer(slug)
        if not row:
            raise Refused(f"no customer {slug}")
        with psycopg.connect(self.admin_url, autocommit=True) as c:
            c.execute(f'DROP DATABASE IF EXISTS "{row[0]}" WITH (FORCE)')
        with self.connect() as c:
            c.execute("DELETE FROM customers WHERE slug = %s", [slug])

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
            c.execute("DELETE FROM login_failures WHERE at < now() - interval '1 year'")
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
