import argparse
import json
import sys

from . import config
from .core import Agent


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dpdp-agent")
    ap.add_argument("-c", "--config", default="config.yaml")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create the consent database tables and check the mapping")
    sub.add_parser("discover", help="list columns that look like personal data")
    sub.add_parser("scan", help="print the counts-only summary")
    sub.add_parser("accept-schema", help="mark current columns as reviewed")
    serve = sub.add_parser("serve", help="run the check and consent API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8700)
    report = sub.add_parser("report", help="send the summary to the platform")
    report.add_argument("url")
    report.add_argument("--token", required=True)
    people = sub.add_parser("staff", help="logins for the consent screen and record lists")
    people.add_argument("action", choices=["add", "remove", "list"])
    people.add_argument("name", nargs="?")
    args = ap.parse_args(argv)
    if args.cmd == "staff" and args.action != "list" and not args.name:
        ap.error("staff add/remove needs a name")

    agent = Agent(config.load(args.config))
    if args.cmd == "init":
        agent.init()
        print("ready")
    elif args.cmd == "discover":
        for d in agent.discover():
            print(f"{d['table']}.{d['column']}  {d['pii']}  {'mapped' if d['mapped'] else 'NOT MAPPED'}")
    elif args.cmd == "scan":
        print(json.dumps(agent.summary(), indent=2))
    elif args.cmd == "staff":
        if args.action == "add":
            print(f"username: {args.name.lower()}\npassword: {agent.ledger.set_staff(args.name)}\n(shown once)")
        elif args.action == "remove":
            print("removed" if agent.ledger.remove_staff(args.name) else "no such staff member")
        else:
            for name, active in agent.ledger.list_staff():
                print(name, "" if active else "(removed)")
    elif args.cmd == "accept-schema":
        agent.accept_schema()
    elif args.cmd == "serve":
        import uvicorn

        from .api import create_app
        agent.init()
        uvicorn.run(create_app(agent), host=args.host, port=args.port)
    elif args.cmd == "report":
        import httpx
        r = httpx.post(args.url.rstrip("/") + "/v1/reports", json=agent.summary(),
                       headers={"Authorization": f"Bearer {args.token}"}, timeout=30)
        if r.status_code != 200:
            sys.exit(f"platform refused the report: {r.status_code} {r.text}")
        print("sent")
