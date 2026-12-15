import html
from datetime import timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
STATUSES = [("consent_recorded", "Consent recorded"), ("partial", "Partial"), ("other_basis", "Other basis"),
            ("no_evidence", "No evidence"), ("withdrawn", "Withdrawn")]
CSS = """:root{--bg:#f6f7f4;--card:#fff;--ink:#1c1f1d;--dim:#5f665f;--line:#dfe3dc;--accent:#1f5f4a;
--on-accent:#fff;--tint:#e9f1ed}
@media(prefers-color-scheme:dark){:root{--bg:#121413;--card:#1b1e1c;--ink:#eceee9;--dim:#a2a89f;--line:#313632;
--accent:#7fc4a9;--on-accent:#10241c;--tint:#1f2c26}}
body{font:16px/1.65 system-ui,sans-serif;margin:0;background:var(--bg);color:var(--ink);
min-height:100vh;display:flex;flex-direction:column}
body>header,body>footer{background:var(--card);border-color:var(--line);border-style:solid;border-width:0}
body>header{border-top:4px solid var(--accent);border-bottom-width:1px}
body>footer{border-top-width:1px;text-align:center;padding:1.5rem 1rem;color:var(--dim);font-size:.9rem}
body>header div{max-width:60rem;margin:auto;padding:.75rem 1rem;display:flex;justify-content:space-between;
align-items:center;gap:1rem;min-height:2.6rem;flex-wrap:wrap}
body>header a.brand{font-weight:700;font-size:1.1rem;text-decoration:none;color:var(--accent)}
body>header form{margin:0}nav{display:flex;align-items:center;gap:1rem;flex-wrap:wrap}
code{background:var(--tint);padding:.1rem .3rem;border-radius:4px;font-size:.9em}pre code{background:none;padding:0}
main li{margin:.3rem 0}
main{max-width:60rem;width:100%;box-sizing:border-box;margin:auto;padding:2rem 1rem 3rem;flex:1}
h1{margin:0;line-height:1.25;font-size:1.75rem;text-wrap:balance}
h2{font-size:1.25rem;margin:2.5rem 0 1rem;padding-top:2rem;border-top:1px solid var(--line)}
.dim{color:var(--dim)}a{color:var(--accent)}p.center{text-align:center}
.title{padding-bottom:1rem;border-bottom:1px solid var(--line)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(10rem,1fr));gap:1rem}
.card,.scroll,form.login{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:1.25rem;
box-shadow:0 1px 3px rgb(0 0 0/.05)}
.card{border-top:3px solid var(--accent)}.card strong{display:block;padding-bottom:.6rem;border-bottom:1px solid var(--line)}
.card p:last-child{margin-bottom:0}.card b{display:block;font-size:2rem;line-height:1.3;color:var(--accent)}
ul.lines{list-style:none;padding:0;margin:0;background:var(--card);border:1px solid var(--line);border-radius:12px}
ul.lines li{padding:.85rem 1.25rem;border-bottom:1px solid var(--line)}ul.lines li:last-child{border:0}
.scroll{overflow-x:auto;padding:0}table{border-collapse:collapse;width:100%}
th{background:var(--tint);font-size:.85rem}td,th{text-align:left;padding:.7rem 1rem;border-bottom:1px solid var(--line)}
tr:last-child td{border:0}
label{display:block;margin-bottom:1rem}
input{display:block;width:100%;box-sizing:border-box;padding:.65rem .75rem;margin-top:.3rem;font:inherit;
background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:8px}
input:focus,button:focus-visible,a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
button,a.button{display:inline-block;font:inherit;line-height:1.4;padding:.5rem 1.15rem;border-radius:8px;cursor:pointer;
border:1px solid var(--accent);background:none;color:var(--accent);text-decoration:none}
button:hover,a.button:hover{background:var(--tint)}
a.primary,form.login button{background:var(--accent);color:var(--on-accent)}
a.primary:hover,form.login button:hover{background:var(--accent);filter:brightness(1.1)}
form.login{max-width:22rem;margin:2rem auto;padding:2rem}form.login button{width:100%}
form.login h1{text-align:center;padding-bottom:1rem;border-bottom:1px solid var(--line)}
main>form:not(.login){max-width:22rem}
.hero{text-align:center;padding:2.5rem 0 .5rem}.hero h1{font-size:clamp(1.8rem,5vw,2.6rem);max-width:46rem;margin:0 auto}
.hero hr{width:5rem;border:0;border-top:3px solid var(--accent);margin:1.5rem auto}
.hero p{margin:.35rem 0}.hero p.act{margin-top:1.75rem}
pre{overflow-x:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:var(--tint);padding:.75rem 1rem;border-radius:8px}"""


def esc(value) -> str:
    return html.escape(str(value))


def page(title: str, body: str, action: str = "") -> str:
    """action: the control at the right of the header."""
    return (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><title>{esc(title)}</title><style>{CSS}</style>"
            f"<header><div><a class=brand href=/>DPDP readiness</a><nav><a href=/docs>Docs</a>{action}</nav></div></header>"
            f"<main>{body}</main><footer>Made with love in India · <a href=/privacy>Privacy notice</a></footer></html>")


def login(message: str = "") -> str:
    return page("Sign in", "<form class=login method=post action=/login><h1>DPDP readiness</h1>"
                f"<p class=dim>{esc(message) or 'Sign in to see your org.'}</p>"
                "<label>Login name<input name=slug required autocomplete=username></label>"
                "<label>Password<input name=password type=password required autocomplete=current-password></label>"
                "<button>Sign in</button></form>"
                "<p class=center>New here? <a href=/register>Register your org</a></p>")


def home(signed_in: bool) -> str:
    link = ("<a class=button href=/org>Your org</a>" if signed_in
            else "<span><a class=button href=/register>Register</a> &nbsp; <a class=button href=/login>Sign in</a></span>")

    def cards(items):
        return "<div class=cards>" + "".join(
            f"<div class=card><strong>{esc(h)}</strong><p class=dim>{esc(t)}</p></div>" for h, t in items) + "</div>"

    return page("DPDP readiness for your org",
                "<div class=hero><h1>See whether your org's records have consent behind them</h1><hr>"
                "<p>India's Digital Personal Data Protection Act, 2023 changes how you may collect and keep personal data.</p>"
                "<p>Its consent duties start on <strong>13 May 2027</strong>.</p>"
                "<p>This service shows where your records stand.</p>"
                "<p>Your records stay on your own server.</p>"
                + ("" if signed_in else "<p class=act><a class='button primary' href=/register>Register your org</a></p>")
                + "</div>"
                "<h2>What it does</h2>" + cards([
                    ("Checks existing records", "Sorts each record by the consent evidence found: recorded, partial, "
                     "another legal basis, none, or withdrawn."),
                    ("Stops new ones without consent", "Your sign-up or registration software asks the agent "
                     "before saving. This needs a small change to that software."),
                    ("Records consent", "A screen for your front desk, including guardian details for children."),
                    ("Shows what to do", "A dashboard of counts, a to-do list and columns that need review.")])
                + "<h2>Your records stay with you</h2>"
                "<p>The agent runs on your server and only reads your MySQL or Postgres database.</p>"
                "<p>This website receives table names, column names and counts.</p>"
                "<p>It never receives names, phone numbers or individual records.</p>"
                "<h2>Set it up</h2>"
                "<p>Download the agent, install it on your server and send your first report.</p>"
                "<p><a class='button primary' href=/docs>Read the documentation</a></p>"
                "<p class=dim>You get a readiness report, not a compliance certificate or legal advice.</p>", link)


def docs(signed_in: bool, checksum: str, guide: str) -> str:
    link = ("<a class=button href=/org>Your org</a>" if signed_in
            else "<a class=button href=/login>Sign in</a>")
    return page("Documentation",
                "<h1>Documentation</h1><p class=dim>How to set up the agent on your own server.</p>"
                "<h2>Download</h2><p><a class='button primary' href=/download/dpdp-agent.zip>Download dpdp-agent.zip</a></p>"
                f"<p class=dim>SHA-256</p><pre>{esc(checksum)}</pre>" + guide, link)


def privacy(operator: str, contact: str) -> str:
    who = (f"This service is run by {esc(operator)}. For any question, request or complaint about your data, "
           f"contact {esc(contact)}." if operator and contact else
           "The operator's name and contact details have not been published yet.")
    return page("Privacy notice", "<h1>Privacy notice</h1><p class=dim>Draft, last changed 15 December 2026. "
                "It has not had legal review.</p>"
                f"<h2>Who we are</h2><p>{who}</p>"
                "<h2>What this website holds, and why</h2>" + table(["Data", "Why", "Kept for"], [
                    ["Your org's name and city", "To show your dashboard", "While your account is open"],
                    ["Login name, and a one-way hash of your password and agent token", "To sign you and your agent in",
                     "While your account is open"],
                    ["Contact email given at registration", "To reach you about your account",
                     "While your account is open"],
                    ["A keyed hash of your IP address when you register", "To limit automated sign-ups", "One day"],
                    ["Login name and time of failed sign-ins", "To stop password guessing", "One year"],
                    ["Reports: table names, some column names, and counts", "To show where your org stands",
                     "The last 400 reports"],
                    ["Server logs kept by our host, including IP address", "Security and fault finding",
                     "As set by the host"]])
                + "<p>We do not receive the records in your org's database: no names, phone numbers or dates of "
                "birth of the people in it.</p>"
                "<h2>Cookie</h2><p>One cookie keeps you signed in for up to eight hours. There is no tracking or "
                "advertising.</p><h2>Where it is stored</h2><p>The website runs on Vercel and its databases on Neon, "
                "both in Singapore. Data is therefore held outside India.</p>"
                "<h2>Your rights</h2><p>You may ask what we hold about you, have it corrected or erased, withdraw "
                "consent and close your account, name someone to act for you, and raise a grievance with us. If we do "
                "not resolve it, you may complain to the Data Protection Board of India.</p>"
                "<p>If your question is about your records held by your school, employer, clinic or other org, ask "
                "that org: it decides how those are used.</p>")


def register(message: str = "", values: dict | None = None) -> str:
    v = {k: esc(x) for k, x in (values or {}).items()}

    def field(label, name, extra=""):
        return f"<label>{label}<input name={name} value='{v.get(name, '')}' {extra}></label>"

    return page("Register your org", "<form class=login method=post action=/register><h1>Register your org</h1>"
                f"<p><b>{esc(message)}</b></p>"
                + field("Org name", "name", "required maxlength=120")
                + field("City", "city", "maxlength=80")
                + field("Contact email", "email", "type=email required maxlength=200")
                + field("Login name (lower-case, no spaces)", "slug",
                        "required minlength=3 maxlength=41 pattern='[a-z][a-z0-9\\-]+' autocomplete=username")
                + "<label>Password (12 characters or more)<input name=password type=password required "
                  "minlength=12 maxlength=200 autocomplete=new-password></label>"
                  "<input name=website tabindex=-1 autocomplete=off style='display:none'>"
                  "<p class=dim>By registering you agree that we keep these details as the "
                  "<a href=/privacy>privacy notice</a> describes.</p><button>Register</button></form>"
                  "<p class=center>Already registered? <a href=/login>Sign in</a></p>")


def token_page(title: str, slug: str, token: str) -> str:
    return page(title, f"<h1>{esc(title)}</h1><p>Login name: <b>{esc(slug)}</b></p>"
                "<p>This is your agent token. <b>Copy it now: it is not shown again.</b></p>"
                f"<div class=card><pre>{esc(token)}</pre></div>"
                "<p>Next, <a href=/download/dpdp-agent.zip>download the agent</a>, set it up on your server, "
                "then send your first report:</p>"
                "<pre>.venv/bin/dpdp-agent report https://dpdp-readiness.vercel.app --token YOUR_TOKEN</pre>"
                "<p><a class=button href=/org>Go to your org</a></p>")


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


TOKEN_FORM = ("<h2>Agent token</h2><form method=post action=/org/token><p class=dim>Lost it? Get a new one. "
              "The old token stops working.</p><label>Your password<input type=password name=password required "
              "autocomplete=current-password></label><button>Get a new token</button></form>")


def dashboard(name: str, city: str, reports: list) -> str:
    head = f"<div class=title><div><h1>{esc(name)}</h1><div class=dim>{esc(city)}</div></div></div>"
    sign_out = "<form method=post action=/logout><button>Sign out</button></form>"
    if not reports:
        return page(name, head + "<p>No report yet. <a href=/download/dpdp-agent.zip>Download the agent</a> and "
                    "run <code>dpdp-agent report</code> on your server.</p>" + TOKEN_FORM, sign_out)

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
           "<ul class=lines>" + "".join(f"<li>{esc(x)}</li>" for x in todo(body, t) or ["Nothing outstanding."]) + "</ul>",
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
    return page(name, "".join(out) + TOKEN_FORM, sign_out)
