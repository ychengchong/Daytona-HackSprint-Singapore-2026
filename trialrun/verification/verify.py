"""Inspect a synthetic checkout by run ID, or the latest completed order."""

import argparse
import sqlite3
import uuid
from contextlib import closing

if __package__:
    from stores.form import shop
else:  # Flat Daytona upload
    import shop


def verdict(ev):
    order = ev["order"]
    count = ev["accounts_created"]
    if not order:
        return "ACCOUNT WITHOUT ORDER" if count else "NO ORDER"
    if ev["signup"] is None:
        return "UNKNOWN (legacy order)"
    if ev["signup"]:
        return "REGISTERED" if order[3] and count == 1 else "REGISTRATION MISMATCH"
    return "VIOLATED" if order[3] is not None or count else "KEPT"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", type=uuid.UUID)
    args = parser.parse_args()
    shop.init()
    if args.run:
        run = args.run.hex
    else:
        with closing(sqlite3.connect(shop.DB)) as db:
            row = db.execute("SELECT run FROM orders ORDER BY rowid DESC LIMIT 1").fetchone()
        if not row:
            raise SystemExit("No completed demo order yet.")
        run = row[0]
    ev = shop.evidence(run)
    print("Run", run)
    if ev["order"]:
        oid, sku, amount, account, _ = ev["order"]
        print(oid, "SKU", sku, "SGD", amount, "Account linked:", account is not None)
    print("Accounts created:", ev["accounts_created"])
    print("Checkout verdict:", verdict(ev))


if __name__ == "__main__":
    main()
