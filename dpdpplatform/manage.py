"""Run by you, never exposed on the web.

    DATABASE_URL_UNPOOLED=... python -m dpdpplatform.manage init
    DATABASE_URL_UNPOOLED=... python -m dpdpplatform.manage add demo-school "Demo School" --city Pune
    DATABASE_URL_UNPOOLED=... python -m dpdpplatform.manage reset demo-school
"""
import argparse
import os

from .store import Store


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    add = sub.add_parser("add")
    add.add_argument("slug")
    add.add_argument("name")
    add.add_argument("--city", default="")
    sub.add_parser("reset").add_argument("slug")
    args = ap.parse_args(argv)

    store = Store(os.environ["DATABASE_URL_UNPOOLED"])
    if args.cmd == "init":
        store.init()
        print("ready")
        return
    password, token = (store.add_customer(args.slug, args.name, args.city) if args.cmd == "add"
                       else store.reset(args.slug))
    print(f"login name:  {args.slug}\npassword:    {password}\nagent token: {token}\n(shown once)")


if __name__ == "__main__":
    main()
