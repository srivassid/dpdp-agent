"""Runs on the customer's server: the check API, the consent API and screen, and the local record list."""
import html
import secrets

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

from .core import Agent, Refused

basic = HTTPBasic(auto_error=False)


class Check(BaseModel):
    table: str
    person_ref: str
    dob: str | None = None
    operation: str = "insert"


class Consent(BaseModel):
    person_ref: str
    purpose: str
    action: str = "granted"
    dob: str | None = None
    guardian_ref: str | None = None
    guardian_proof: str | None = None


def page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(
        f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        f"<title>{html.escape(title)}</title><style>body{{font:16px system-ui;max-width:44rem;margin:2rem auto;"
        f"padding:0 1rem}}label{{display:block;margin:.8rem 0}}td,th{{border:1px solid #ccc;padding:.3rem .6rem}}"
        f"table{{border-collapse:collapse}}</style><h1>{html.escape(title)}</h1>{body}")


def create_app(agent: Agent) -> FastAPI:
    app = FastAPI(title="DPDP consent agent")

    def auth(request: Request, creds: HTTPBasicCredentials | None = Depends(basic)):
        given = creds.password if creds else request.headers.get("authorization", "").removeprefix("Bearer ")
        if not secrets.compare_digest(given.encode(), agent.cfg.api_key.encode()):
            raise HTTPException(401, "bad or missing key", {"WWW-Authenticate": "Basic"})

    def guard(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Refused as e:
            raise HTTPException(422, str(e))

    @app.post("/v1/check", dependencies=[Depends(auth)])
    def check(body: Check):
        return guard(agent.check, body.table, body.person_ref, body.dob, body.operation)

    @app.post("/v1/consents", dependencies=[Depends(auth)])
    def consent(body: Consent):
        guard(agent.record_consent, body.person_ref, body.purpose, body.action, body.dob,
              body.guardian_ref, body.guardian_proof)
        return {"recorded": True}

    def form(message: str = "") -> HTMLResponse:
        boxes = "".join(
            f"<label><input type=checkbox name=purpose value='{html.escape(p.code)}'> "
            f"<b>{html.escape(p.code)}</b><br>{html.escape(p.notice)}</label>"
            for p in agent.cfg.purposes.values() if p.basis == "consent")
        return page("Record consent", f"<p><b>{html.escape(message)}</b></p><form method=post>"
                    "<label>Admission or patient number <input name=person_ref required></label>"
                    "<label>Date of birth <input type=date name=dob required></label>"
                    "<label>Guardian phone or ID (under 18) <input name=guardian_ref></label>"
                    "<label>Proof checked for the guardian <input name=guardian_proof></label>"
                    f"{boxes}<button>Save consent</button></form>")

    @app.get("/consent", dependencies=[Depends(auth)])
    def consent_screen():
        return form()

    @app.post("/consent", dependencies=[Depends(auth)])
    def consent_submit(request: Request, person_ref: str = Form(), dob: str = Form(),
                       guardian_ref: str = Form(""), guardian_proof: str = Form(""),
                       purpose: list[str] = Form([])):
        origin = request.headers.get("origin")
        if origin and origin.split("//")[-1] != request.headers.get("host"):
            raise HTTPException(403, "cross-site form post")
        if not purpose:
            return form("Nothing saved: tick at least one purpose.")
        try:
            for p in purpose:
                agent.record_consent(person_ref, p, "granted", dob, guardian_ref, guardian_proof, "screen")
        except Refused as e:
            return form(f"Not saved: {e}")
        return form("Saved.")

    @app.get("/records/{table}", dependencies=[Depends(auth)])
    def records(table: str, status: str | None = None):
        if table not in agent.cfg.tables:
            raise HTTPException(404, "table is not mapped")
        shown, rows = 0, []
        for r in agent.records(table):
            if status and r["status"] != status:
                continue
            rows.append(f"<tr><td>{html.escape(str(r['ref']))}</td><td>{r['status']}</td>"
                        f"<td>{'yes' if r['child'] else ''}</td><td>{'yes' if r['past_retention'] else ''}</td></tr>")
            shown += 1
            if shown == 1000:
                break
        return page(f"{table}: record list", "<p>Stays on this server. First 1000 matches.</p><table>"
                    "<tr><th>Record</th><th>Status</th><th>Child</th><th>Past retention</th></tr>"
                    + "".join(rows) + "</table>")

    @app.get("/v1/summary", dependencies=[Depends(auth)])
    def summary():
        return agent.summary()

    return app
