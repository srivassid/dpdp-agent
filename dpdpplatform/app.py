"""The customer portal. Accepts only names and counts: any other field is refused."""
import hashlib
import hmac
import os
import time
from typing import Literal

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from . import pages
from .kit import agent_zip
from .store import Store

SESSION_SECONDS = 8 * 3600
COOKIE = "session"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Name = Field(max_length=128)
Count = Field(ge=0)


class Status(Strict):
    consent_recorded: int = Count
    partial: int = Count
    other_basis: int = Count
    no_evidence: int = Count
    withdrawn: int = Count


class TableReport(Strict):
    table: str = Name
    mode: Literal["monitor", "enforce"]
    records: int = Count
    children: int = Count
    age_unknown: int = Count
    past_retention: int = Count
    status: Status


class Checks(Strict):
    allowed: int = Count
    rejected: int = Count
    would_reject: int = Count


class Column(Strict):
    table: str = Name
    column: str = Name
    pii: str | None = Field(max_length=32)


class Report(Strict):
    tables: list[TableReport] = Field(max_length=500)
    checks: Checks
    unmapped_pii: list[Column] = Field(max_length=5000)
    new_columns: list[Column] = Field(max_length=5000)


def create_app(store: Store, session_secret: str, secure_cookie: bool = True) -> FastAPI:
    if len(session_secret) < 32:
        raise ValueError("SESSION_SECRET must be at least 32 characters")
    app = FastAPI(title="DPDP platform", docs_url=None, redoc_url=None, openapi_url=None)

    def sign(slug: str, expires: int, password_hash: str) -> str:
        # Tied to the password hash, so resetting a password ends that customer's sessions.
        message = f"{slug}|{expires}|{password_hash}".encode()
        return hmac.new(session_secret.encode(), message, hashlib.sha256).hexdigest()

    def signed_in(request: Request) -> str | None:
        """The database of whoever holds the cookie. Nothing in the URL chooses it."""
        try:
            slug, expires, mac = request.cookies.get(COOKIE, "").split("|")
            if int(expires) < time.time():
                return None
        except ValueError:
            return None
        row = store.customer(slug)
        if not row or not hmac.compare_digest(mac.encode(), sign(slug, int(expires), row[1]).encode()):
            return None
        return row[0]

    def same_site(request: Request) -> None:
        origin = request.headers.get("origin")
        if origin and origin.split("//")[-1] != request.headers.get("host"):
            raise HTTPException(403, "cross-site form post")

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
                                       "frame-ancestors 'none'"})
        return response

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        return pages.home(bool(signed_in(request)), hashlib.sha256(agent_zip()).hexdigest())

    @app.get("/login", response_class=HTMLResponse)
    def login_form(request: Request):
        return RedirectResponse("/school", 303) if signed_in(request) else pages.login()

    @app.get("/school", response_class=HTMLResponse)
    def school(request: Request):
        dbname = signed_in(request)
        return pages.dashboard(*store.school(dbname)) if dbname else RedirectResponse("/login", 303)

    @app.get("/download/dpdp-agent.zip")
    def download():
        return Response(agent_zip(), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="dpdp-agent.zip"'})

    @app.post("/login")
    def login(request: Request, slug: str = Form(), password: str = Form()):
        same_site(request)
        slug = slug.strip().lower()
        password_hash = store.login(slug, password)
        if not password_hash:
            return HTMLResponse(pages.login("Wrong name or password, or too many tries. Wait 15 minutes."), 401)
        expires = int(time.time()) + SESSION_SECONDS
        response = RedirectResponse("/school", 303)
        response.set_cookie(COOKIE, f"{slug}|{expires}|{sign(slug, expires, password_hash)}", httponly=True,
                            secure=secure_cookie, samesite="lax", max_age=SESSION_SECONDS)
        return response

    @app.post("/logout")
    def logout(request: Request):
        same_site(request)
        response = RedirectResponse("/", 303)
        response.delete_cookie(COOKIE)
        return response

    @app.post("/v1/reports")
    def receive(report: Report, request: Request):
        dbname = store.by_token(request.headers.get("authorization", "").removeprefix("Bearer "))
        if not dbname:
            raise HTTPException(401, "bad token")
        store.save_report(dbname, report.model_dump())
        return {"received": True}

    return app


def from_env() -> FastAPI:
    url = os.environ.get("DATABASE_URL") or os.environ["DATABASE_URL_UNPOOLED"]
    return create_app(Store(url), os.environ["SESSION_SECRET"])
