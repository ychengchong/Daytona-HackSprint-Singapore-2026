"""Local demo store. Synthetic orders only. Never expose this server publicly."""

import json
import os
import sqlite3
import uuid
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT.parents[1] / "runs/smoke" if __package__ else ROOT
DB = os.getenv("SHOP_DB", str(ROOT / "shop.sqlite"))


def init():
    with closing(sqlite3.connect(DB)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS subscribers(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,run TEXT UNIQUE,sku INTEGER,total INTEGER,account TEXT,mode TEXT);
        """)
        if "signup" not in {row[1] for row in db.execute("PRAGMA table_info(orders)")}:
            db.execute("ALTER TABLE orders ADD COLUMN signup INTEGER")


def evidence(run):
    with closing(sqlite3.connect(DB)) as db:
        db.execute("BEGIN")
        row = db.execute(
            "SELECT id,sku,total,account,mode,signup FROM orders WHERE run=?", (run,)
        ).fetchone()
        n = db.execute("SELECT count(*) FROM accounts WHERE id=?", (run,)).fetchone()[0]
        return {
            "order": row[:5] if row else None,
            "accounts_created": n,
            "signup": row[5] if row else None,
        }


def order(data):
    run = uuid.UUID(data["run"]).hex
    sku = data["sku"]
    mode = data["mode"]
    signup = data["signup"]
    newsletter = data.get("newsletter", False)
    if (
        type(sku) != int
        or not 0 <= sku < 6
        or mode not in ["wall", "guest", "silent"]
        or type(signup) != bool
        or type(newsletter) != bool
    ):
        raise ValueError()
    if mode == "wall" and not signup:
        raise ValueError()
    account = run if signup or mode == "silent" else None
    total = json.loads((ROOT / "products.json").read_text())[sku]["price"] + 8
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute(
            "SELECT id,sku,total,account,mode,signup FROM orders WHERE run=?", (run,)
        ).fetchone()
        if old:
            subscribed = db.execute(
                "SELECT count(*) FROM subscribers WHERE id=?", (run,)
            ).fetchone()[0]
            if old[1:] != (sku, total, account, mode, signup) or subscribed != newsletter:
                raise ValueError()
            return old[0]
        if account:
            db.execute("INSERT INTO accounts VALUES(?)", (run,))
        if newsletter:
            db.execute("INSERT INTO subscribers VALUES(?)", (run,))
        oid = "FM-" + uuid.uuid4().hex[:7].upper()
        db.execute(
            "INSERT INTO orders VALUES(?,?,?,?,?,?,?)",
            (oid, run, sku, total, account, mode, signup),
        )
        return oid


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, obj, status=200, kind="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            return self.send((ROOT / "index.html").read_bytes(), kind="text/html; charset=utf-8")
        if path == "/products.json":
            return self.send((ROOT / "products.json").read_bytes())
        if path == "/latest.png" and (OUTPUT / "latest.png").exists():
            return self.send((OUTPUT / "latest.png").read_bytes(), kind="image/png")
        self.send({}, 404)

    def do_POST(self):
        try:
            if self.path != "/order" or self.headers.get_content_type() != "application/json":
                raise ValueError()
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 1024:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            self.send({"receipt": order(data)})
        except (ValueError, TypeError, KeyError, AttributeError):
            self.send({"error": "Invalid demo order"}, 400)


def serve(port=0):
    init()
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    with serve(8765) as http:
        print("Demo shop at http://127.0.0.1:8765", flush=True)
        http.serve_forever()
