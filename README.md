# dpdp-agent

Runs on an org's own server. It stops new records being saved without consent (when their
software asks it first), and reports how much of the existing data has consent evidence.

- Their database (MySQL or Postgres) is only read.
- Consent goes into a new database the agent owns, with people stored as keyed hashes.
- The platform receives table and column names and counts. No records.

This is a readiness tool, not a compliance certificate. The rules in `dpdpagent/rules.py` have not been
reviewed by a lawyer.

## Try it

```sh
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
# create two empty databases: one with their data (or run demo/seed.py on it), one for consent
export DPDP_SOURCE_URL=postgresql+psycopg://reader:PASSWORD@localhost:5432/school     # or mysql+pymysql://...
export DPDP_CONSENT_URL=postgresql+psycopg://agent:PASSWORD@localhost:5432/consent
export DPDP_SECRET=$(openssl rand -hex 32) DPDP_API_KEY=$(openssl rand -hex 24)   # save both
cp config.example.yaml config.yaml      # edit the tables and notices
.venv/bin/dpdp-agent discover           # personal-data columns you may have missed
.venv/bin/dpdp-agent init
.venv/bin/dpdp-agent staff add asha        # one login per person; prints a password
.venv/bin/dpdp-agent scan               # counts only
.venv/bin/dpdp-agent serve              # http://127.0.0.1:8700/consent and /records/students
```

`demo/seed.py URL` **drops and recreates** tables named `students` and `staff`. Use it on an empty database only.

The browser asks for a staff login (`dpdp-agent staff add NAME`). The API key is only for software.
Each consent purpose needs a full notice: see `notice.template.yaml`.

## Test database

A made-up school (tables `students` and `staff`) and the agent's empty consent tables. Load each into its own
new database:

```sh
psql -d school  -f demo/sql/school.postgres.sql    # consent database: demo/sql/consent.postgres.sql
mysql school    <  demo/sql/school.mysql.sql       # consent database: demo/sql/consent.mysql.sql
```

The consent files are only for looking at the structure; `dpdp-agent init` creates these tables itself.

## The one change their software needs

Before saving a sign-up or registration:

```sh
curl -H "Authorization: Bearer $DPDP_API_KEY" -H 'Content-Type: application/json' \
  -d '{"table":"students","person_ref":"A100","dob":"2016-02-01","operation":"insert"}' \
  http://127.0.0.1:8700/v1/check
```

Save only if the answer has `"allowed": true`. Treat an error or a timeout as no. Urgent writes (a hospital emergency, say) need their own
path that does not wait for this; that is not built.

Consent is recorded on the `/consent` screen or with `POST /v1/consents`.

Start each table in `mode: monitor` (logs what it would reject), then switch to `enforce`.

## Your platform (on Vercel)

Each customer has their own Postgres database and login, and sees only their own org. A registry database
maps logins to databases. All of them are on one Postgres server (Neon), so this is separation by the
application, not separate servers.

Vercel needs `DATABASE_URL` (or `DATABASE_URL_UNPOOLED`) and `SESSION_SECRET`. Set `OPERATOR_NAME` and
`OPERATOR_CONTACT` so that `/privacy` says who runs the service. Deploy with `vercel --prod`;
`.vercelignore` uploads only the portal.

Orgs register themselves at `/register`: at most 3 a day from one network, 30 a day in all, and `MAX_ORGS`
(default 40, as each database takes about 8 MB) in total. Email addresses are not verified, and a forgotten password needs `reset` from you.
Run `manage init` once after upgrading.

From your own machine, with `DATABASE_URL_UNPOOLED` set, you can also add, list and remove orgs:

```sh
python -m dpdpplatform.manage add demo-school "Demo School" --city Pune   # prints password and agent token
python -m dpdpplatform.manage reset demo-school                           # new password and token
python -m dpdpplatform.manage list
python -m dpdpplatform.manage delete some-org --yes                       # drops its database
```

The customer's server then sends its counts (schedule nightly):

```sh
.venv/bin/dpdp-agent report https://YOUR-SITE --token THEIR_TOKEN
```

## What it does not do

- **It cannot stop a write that does not ask it.** Imports, admin tools and other apps go straight to the
  database. The next scan counts those records as `no_evidence`.
- A tick on the desk screen records that staff say consent was given. There is no OTP or parent verification.
- The retention check counts old rows by the created date. It does not know if a law requires keeping them.
- Postgres tables are read from the default schema only.
- `person_key` must be known before saving (an account or admission number, not an auto-increment id).
- No HTTPS of its own, no Docker image. Keep it on localhost or behind a TLS proxy.
- On MySQL, `TRUNCATE` bypasses the append-only triggers: do not grant the agent's user `DROP`. Creating the
  triggers may need `log_bin_trust_function_creators=1` when binary logging is on.

## Tests

`TEST_PG` / `TEST_MYSQL` are admin URLs without a database name. The tests **drop and recreate** databases
named `school` and `consent`, so point them at a throwaway server.

```sh
TEST_PG=postgresql+psycopg://postgres:pw@127.0.0.1:55432 TEST_MYSQL=mysql+pymysql://u:pw@127.0.0.1:53306 .venv/bin/pytest
```
