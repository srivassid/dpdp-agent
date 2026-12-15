"""The customer portal. Accepts only names and counts: any other field is refused."""
import hashlib
import hmac
import os
import re
import time
from typing import Literal

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from . import pages
from .docs import guide
from .kit import agent_zip
from .store import Refused, Store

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


def create_app(store: Store, session_secret: str, secure_cookie: bool = True,
               operator: str = "", contact: str = "") -> FastAPI:
    if len(session_secret) < 32:
        raise ValueError("SESSION_SECRET must be at least 32 characters")
    app = FastAPI(title="DPDP platform", docs_url=None, redoc_url=None, openapi_url=None)

    def sign(slug: str, expires: int, password_hash: str) -> str:
        # Tied to the password hash, so resetting a password ends that customer's sessions.
        message = f"{slug}|{expires}|{password_hash}".encode()
        return hmac.new(session_secret.encode(), message, hashlib.sha256).hexdigest()

    def signed_in(request: Request) -> tuple[str, str] | None:
        """(login name, database) of whoever holds the cookie. Nothing in the URL chooses it."""
        try:
            slug, expires, mac = request.cookies.get(COOKIE, "").split("|")
            if int(expires) < time.time():
                return None
        except ValueError:
            return None
        row = store.customer(slug)
        if not row or not hmac.compare_digest(mac.encode(), sign(slug, int(expires), row[1]).encode()):
            return None
        return slug, row[0]

    def start_session(response, slug: str, password_hash: str):
        expires = int(time.time()) + SESSION_SECONDS
        response.set_cookie(COOKIE, f"{slug}|{expires}|{sign(slug, expires, password_hash)}", httponly=True,
                            secure=secure_cookie, samesite="lax", max_age=SESSION_SECONDS)
        return response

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
        return pages.home(bool(signed_in(request)))

    @app.get("/login", response_class=HTMLResponse)
    def login_form(request: Request):
        return RedirectResponse("/org", 303) if signed_in(request) else pages.login()

    @app.get("/org", response_class=HTMLResponse)
    def org(request: Request):
        who = signed_in(request)
        return pages.dashboard(*store.school(who[1])) if who else RedirectResponse("/login", 303)

    @app.get("/register", response_class=HTMLResponse)
    def register_form(request: Request):
        return RedirectResponse("/org", 303) if signed_in(request) else pages.register()

    @app.post("/register", response_class=HTMLResponse)
    def register(request: Request, name: str = Form(""), city: str = Form(""), email: str = Form(""),
                 slug: str = Form(""), password: str = Form(""), website: str = Form("")):
        same_site(request)
        slug, email = slug.strip().lower(), email.strip()
        values = {"name": name, "city": city, "email": email, "slug": slug}

        def again(message):
            return HTMLResponse(pages.register(message, values), 400)

        if website:  # a field people never see; scripts fill it in
            return again("Registration failed.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 200:
            return again("Enter a contact email address.")
        address = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
        network = hmac.new(session_secret.encode(), address.encode(), hashlib.sha256).hexdigest()
        try:
            _, token = store.add_customer(slug, name, city, email, password, network)
        except Refused as e:
            return again(str(e))
        response = HTMLResponse(pages.token_page("Your org is registered", slug, token))
        return start_session(response, slug, store.customer(slug)[1])

    @app.post("/org/token", response_class=HTMLResponse)
    def token_again(request: Request, password: str = Form("")):
        same_site(request)
        who = signed_in(request)
        if not who:
            return RedirectResponse("/login", 303)
        token = store.new_token(who[0], password)
        if not token:
            return HTMLResponse(pages.page("Wrong password", "<p>Wrong password. The token was not changed.</p>"
                                           "<p><a href=/org>Back</a></p>"), 401)
        return pages.token_page("Your new agent token", who[0], token)

    @app.get("/docs", response_class=HTMLResponse)
    def documentation(request: Request):
        return pages.docs(bool(signed_in(request)), hashlib.sha256(agent_zip()).hexdigest(), guide())

    @app.get("/privacy", response_class=HTMLResponse)
    def privacy():
        return pages.privacy(operator, contact)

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
        return start_session(RedirectResponse("/org", 303), slug, password_hash)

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
    store = Store(url, admin_url=os.environ.get("DATABASE_URL_UNPOOLED"),
                  max_orgs=int(os.environ.get("MAX_ORGS", "40")))
    return create_app(store, os.environ["SESSION_SECRET"], operator=os.environ.get("OPERATOR_NAME", ""),
                      contact=os.environ.get("OPERATOR_CONTACT", ""))
