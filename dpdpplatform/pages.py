import html
from datetime import timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
STATUSES = [("consent_recorded", "Consent recorded"), ("partial", "Partial"), ("other_basis", "Other basis"),
            ("no_evidence", "No evidence"), ("withdrawn", "Withdrawn")]
CSS = """:root{--bg:#f7f7f5;--card:#fff;--ink:#1c1c1a;--dim:#66665f;--line:#e2e2dc;--accent:#1f5f4a}
@media(prefers-color-scheme:dark){:root{--bg:#141413;--card:#1e1e1c;--ink:#ecece7;--dim:#a3a39b;--line:#33332f;--accent:#7fc4a9}}
body{font:15px/1.5 system-ui,sans-serif;margin:0;background:var(--bg);color:var(--ink);
min-height:100vh;display:flex;flex-direction:column}
body>header,body>footer{background:var(--card);border-color:var(--line);border-style:solid;border-width:0}
body>header{border-bottom-width:1px}body>footer{border-top-width:1px;text-align:center;padding:1rem;color:var(--dim)}
body>header div{max-width:60rem;margin:auto;padding:.75rem 1rem;display:flex;justify-content:space-between;
align-items:center;gap:1rem;min-height:2.4rem}body>header a.brand{font-weight:700;text-decoration:none;color:var(--ink)}
body>header form{margin:0}
main{max-width:60rem;width:100%;box-sizing:border-box;margin:auto;padding:1.5rem 1rem;flex:1}
.title{display:flex;justify-content:space-between;gap:1rem}
h1{margin:0}.dim{color:var(--dim)}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr));gap:.75rem}
.card,.scroll,form.login{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:1rem}
.card b{display:block;font-size:1.8rem}.scroll{overflow-x:auto;padding:0}table{border-collapse:collapse;width:100%}
td,th{text-align:left;padding:.5rem .75rem;border-bottom:1px solid var(--line)}
input{display:block;width:100%;box-sizing:border-box;padding:.5rem;margin:.25rem 0 1rem;font:inherit}
button{font:inherit;padding:.45rem 1rem;border-radius:6px;border:1px solid var(--accent);background:none;color:var(--accent);cursor:pointer}
form.login{max-width:20rem;margin:12vh auto}a{color:var(--accent)}p.center{text-align:center}
a.button{display:inline-block;text-decoration:none;border:1px solid var(--accent);border-radius:6px;padding:.45rem 1rem}
.hero{padding:2.5rem 0 1rem}.hero h1{font-size:2rem;line-height:1.2}pre{overflow-x:auto}"""


def esc(value) -> str:
    return html.escape(str(value))


def page(title: str, body: str, action: str = "") -> str:
    """action: the control at the right of the header."""
    return (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><title>{esc(title)}</title><style>{CSS}</style>"
            f"<header><div><a class=brand href=/>DPDP readiness</a>{action}</div></header>"
            f"<main>{body}</main><footer>Made with love in India</footer></html>")


def login(message: str = "") -> str:
    return page("Sign in", "<form class=login method=post action=/login><h1>DPDP readiness</h1>"
                f"<p class=dim>{esc(message) or 'Sign in to see your school.'}</p>"
                "<label>Login name<input name=slug required autocomplete=username></label>"
                "<label>Password<input name=password type=password required autocomplete=current-password></label>"
                "<button>Sign in</button></form>"
                "<p class=center><a href=/>Back to home</a></p>")


def home(signed_in: bool, checksum: str) -> str:
    link = ("<a class=button href=/school>Your school</a>" if signed_in
            else "<a class=button href=/login>Sign in</a>")

    def cards(items):
        return "<div class=cards>" + "".join(
            f"<div class=card><strong>{esc(h)}</strong><p class=dim>{esc(t)}</p></div>" for h, t in items) + "</div>"

    return page("DPDP readiness for schools and hospitals",
                "<div class=hero><h1>See whether your school or hospital records have consent behind them</h1>"
                "<p>India's Digital Personal Data Protection Act, 2023 changes how you may collect and keep personal "
                "data. Its consent duties start on 13 May 2027. This service shows where your records stand, "
                "and your records stay on your own server.</p></div>"
                "<h2>What it does</h2>" + cards([
                    ("Checks existing records", "Sorts each record by the consent evidence found: recorded, partial, "
                     "another legal basis, none, or withdrawn."),
                    ("Stops new ones without consent", "Your admission or registration software asks the agent "
                     "before saving. This needs a small change to that software."),
                    ("Records consent", "A screen for your front desk, including guardian details for children."),
                    ("Shows what to do", "A dashboard of counts, a to-do list and columns that need review.")])
                + "<h2>Your records stay with you</h2><p>The agent runs on your server and only reads your MySQL or "
                "Postgres database. This website receives table names, column names and counts. It never receives "
                "names, phone numbers or individual records.</p>"
                "<h2 id=agent>Get the agent</h2><div class=card><p>Needs Python 3.11 or newer and a new, empty "
                "database for consent. Setup steps are in the README inside.</p>"
                "<p><a class=button href=/download/dpdp-agent.zip>Download dpdp-agent.zip</a></p>"
                f"<p class=dim>SHA-256</p><pre class=dim>{esc(checksum)}</pre>"
                "<p class=dim>To send results to your dashboard you also need the token issued with your login.</p>"
                "</div><h2>What it does not do</h2><ul>"
                "<li>It gives a readiness report, not a compliance certificate, and it is not legal advice.</li>"
                "<li>It cannot block software that does not ask it, such as bulk imports or admin tools.</li>"
                "<li>It does not verify a guardian's identity.</li></ul>"
                "<p class=dim>Logins are created for each school or hospital by the operator of this service.</p>", link)


def table(headers: list[str], rows: list[list]) -> str:
    return ("<div class=scroll><table><tr>" + "".join(f"<th>{esc(h)}</th>" for h in headers) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in row) + "</tr>" for row in rows)
            + "</table></div>")


def totals(body: dict) -> dict:
    out = {key: sum(t["status"][key] for t in body["tables"]) for key, _ in STATUSES}
    for key in ("records", "children", "age_unknown", "past_retention"):
        out[key] = sum(t[key] for t in body["tables"])
    return out


def todo(body: dict, t: dict) -> list[str]:
    def n(count, one, many):
        return f"{count} {one if count == 1 else many}"

    found = []
    if t["no_evidence"]:
        found.append(f"{n(t['no_evidence'], 'record has', 'records have')} no consent evidence. "
                     "Look for paper forms, declare another legal basis, or ask for consent.")
    if t["partial"]:
        found.append(f"{n(t['partial'], 'record has', 'records have')} partial consent. "
                     "Send a notice or complete the record.")
    if t["withdrawn"]:
        found.append(f"{n(t['withdrawn'], 'record has', 'records have')} withdrawn consent. Stop that use.")
    if t["age_unknown"]:
        found.append(f"{n(t['age_unknown'], 'record has', 'records have')} no date of birth, "
                     "so children cannot be identified.")
    if t["past_retention"]:
        found.append(f"Review {n(t['past_retention'], 'record', 'records')} older than your retention period.")
    if body["new_columns"]:
        found.append(f"Review {n(len(body['new_columns']), 'new database column', 'new database columns')}.")
    if body["unmapped_pii"]:
        found.append(f"{n(len(body['unmapped_pii']), 'column looks', 'columns look')} like personal data "
                     "but no purpose is set.")
    if any(x["mode"] == "monitor" for x in body["tables"]):
        found.append("Blocking is off for at least one table (monitor mode).")
    return found


def dashboard(name: str, city: str, reports: list) -> str:
    head = f"<div class=title><div><h1>{esc(name)}</h1><div class=dim>{esc(city)}</div></div></div>"
    sign_out = "<form method=post action=/logout><button>Sign out</button></form>"
    if not reports:
        return page(name, head + "<p>No report yet. Run <code>dpdp-agent report</code> on your server.</p>", sign_out)

    def when(at):
        return at.astimezone(IST).strftime("%d %b %Y, %H:%M IST")

    at, body = reports[0]
    t = totals(body)
    covered = t["consent_recorded"] + t["other_basis"]
    share = f"{100 * covered // t['records']}%" if t["records"] else "n/a"
    cards = [("Records", t["records"]), ("Consent or other basis", share), ("No evidence", t["no_evidence"]),
             ("Children", t["children"]), ("New records that would be or were rejected",
                                          body["checks"]["rejected"] + body["checks"]["would_reject"])]
    columns = [[c["table"], c["column"], c["pii"] or "unknown", "new"] for c in body["new_columns"]]
    columns += [[c["table"], c["column"], c["pii"] or "unknown", "no purpose set"] for c in body["unmapped_pii"]]
    out = [head, f"<p class=dim>Last report {when(at)}. A readiness report, not a compliance certificate.</p>",
           "<div class=cards>" + "".join(f"<div class=card>{esc(k)}<b>{esc(v)}</b></div>" for k, v in cards)
           + "</div>", "<h2>To do</h2>",
           "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in todo(body, t) or ["Nothing outstanding."]) + "</ul>",
           "<h2>By table</h2>",
           table(["Table", "Mode", "Records"] + [label for _, label in STATUSES],
                 [[x["table"], x["mode"], x["records"]] + [x["status"][k] for k, _ in STATUSES]
                  for x in body["tables"]])]
    if columns:
        out += ["<h2>Columns to review</h2>", table(["Table", "Column", "Looks like", "Why"], columns)]
    history = []
    for when_at, old in reports:
        x = totals(old)
        history.append([when(when_at), x["records"], x["consent_recorded"], x["no_evidence"], x["withdrawn"]])
    out += ["<h2>History</h2>", table(["Report", "Records", "Consent recorded", "No evidence", "Withdrawn"], history)]
    return page(name, "".join(out), sign_out)
