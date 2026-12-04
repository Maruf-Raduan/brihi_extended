"""agri-db: migrations and seeding.   Examples:

    agri-db migrate            apply pending migrations
    agri-db status             show applied / pending
    agri-db rollback --steps 1
    agri-db new add_something  create migrations/NNNN_add_something.sql
    agri-db seed [--only a,b] [--force] [--demo]
    agri-db setup              migrate + seed
    agri-db reset --yes        DEV ONLY: drop the public schema
"""
import argparse
import sys

from agri.db import migrate as mig
from agri.db import seed as seeding
from agri.db.pool import connect


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agri-db", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("migrate"); m.add_argument("--to")
    sub.add_parser("status")
    r = sub.add_parser("rollback"); r.add_argument("--steps", type=int, default=1)
    nw = sub.add_parser("new"); nw.add_argument("name")
    sd = sub.add_parser("seed"); sd.add_argument("--only"); sd.add_argument("--force", action="store_true")
    sd.add_argument("--demo", action="store_true", help="also create the demo farmer (dev only)")
    st = sub.add_parser("setup"); st.add_argument("--demo", action="store_true")
    rs = sub.add_parser("reset"); rs.add_argument("--yes", action="store_true")
    a = p.parse_args(argv)

    if a.cmd == "new":
        print(mig.create(a.name))
        return 0
    with connect() as conn:
        try:
            if a.cmd == "migrate":
                done = mig.migrate(conn, target=a.to)
                print("applied:", ", ".join(done) if done else "nothing to do")
            elif a.cmd == "status":
                for row in mig.status(conn):
                    print(f"{row['version']}  {row['state']:<12} {row['name']}")
            elif a.cmd == "rollback":
                print("reverted:", ", ".join(mig.rollback(conn, steps=a.steps)) or "nothing")
            elif a.cmd in ("seed", "setup"):
                if a.cmd == "setup":
                    done = mig.migrate(conn)
                    print("applied:", ", ".join(done) if done else "no pending migrations")
                only = a.only.split(",") if getattr(a, "only", None) else None
                for row in seeding.run(conn, only=only, force=getattr(a, "force", False)):
                    print(f"  {row['seed']:<32} {row['state']:<10} {'' if row['rows'] is None else row['rows']}")
                if a.demo:
                    from agri.db.demo import seed_demo
                    print("demo:", seed_demo(conn))
            elif a.cmd == "reset":
                if not a.yes:
                    print("refusing: pass --yes (this drops everything)", file=sys.stderr)
                    return 2
                mig.reset(conn)
                print("schema dropped")
        except mig.MigrationError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
