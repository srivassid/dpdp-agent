# dpdp-agent

Runs on your own server. It only reads your MySQL or Postgres database. Consent is stored in a second, new
database that you create. Your online dashboard receives table names, column names and counts, never records.

You need Python 3.11 or newer.

## Set up

The example config uses a school (`students`) as a sample. Replace it with your own tables.

1. Register your org at https://dpdp-readiness.vercel.app/register and keep the agent token it shows.
2. Create an empty database for consent, a user for it, and a user with **SELECT only** on your existing database.
3. Unzip the download, open a terminal in that folder and run:

```sh
python3 -m venv .venv && .venv/bin/pip install .
export DPDP_SOURCE_URL=postgresql+psycopg://reader:PASSWORD@localhost:5432/school   # or mysql+pymysql://...
export DPDP_CONSENT_URL=postgresql+psycopg://agent:PASSWORD@localhost:5432/consent
export DPDP_SECRET=$(openssl rand -hex 32) DPDP_API_KEY=$(openssl rand -hex 24)     # save both somewhere safe
cp config.example.yaml config.yaml    # edit: your tables, columns, purposes and notices
.venv/bin/dpdp-agent discover         # lists columns that look like personal data
.venv/bin/dpdp-agent init
.venv/bin/dpdp-agent staff add asha        # one login per person; prints a password
.venv/bin/dpdp-agent scan             # counts only
.venv/bin/dpdp-agent report https://dpdp-readiness.vercel.app --token YOUR_TOKEN
.venv/bin/dpdp-agent serve            # http://127.0.0.1:8700/consent and /records/students
```

On the two local pages, each person signs in with their own staff login. The API key is only for software.
`staff add NAME` again gives a new password; `staff remove NAME` closes a login.

Every consent purpose needs a notice with all the items in `notice.template.yaml`. To withdraw consent, staff
enter the person's number, tick the purpose and press **Withdraw consent**.

Keep `DPDP_SECRET` unchanged: without it, recorded consent can no longer be matched to people.
Run `report` every night (cron) to keep the dashboard current.

**Upgrading:** replace any old `notice:` line in `config.yaml` with a `notices:` block, run `init` again and
add your staff logins.

## Blocking new records without consent

Your sign-up or registration software must ask before saving:

```sh
curl -H "Authorization: Bearer $DPDP_API_KEY" -H 'Content-Type: application/json' \
  -d '{"table":"students","person_ref":"A100","dob":"2016-02-01","operation":"insert"}' \
  http://127.0.0.1:8700/v1/check
```

Save only if the answer has `"allowed": true`. Start with `mode: monitor`, which logs without blocking, then
change to `enforce`.

## Limits

- Writes that do not call the check (imports, admin tools, other apps) are not blocked.
- Guardian consent is recorded on staff's word; there is no OTP or parent verification.
- The agent has no HTTPS of its own. Keep it on localhost or behind a TLS proxy.
- If some records must be saved urgently, your software needs a path that does not wait for the check.
- This produces a readiness report, not a compliance certificate. It has not had legal review.
