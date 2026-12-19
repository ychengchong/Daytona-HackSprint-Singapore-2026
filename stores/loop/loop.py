"""Loop Bikes: a second demo app, built differently from the shop, to show TrialRun is not tied to one app."""

import os
import sqlite3
import uuid
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

DB = os.getenv("SHOP_DB", str(Path(__file__).with_name("loop.sqlite")))
STYLE = """<style>body{margin:0;background:#0e3b3a;color:#0d2625;font:17px/1.5 Verdana,sans-serif}
main{max-width:520px;margin:34px auto;background:#f4fbf7;border-radius:6px;padding:30px 34px}h1{font-size:30px;margin:0 0 8px}
button{display:block;width:100%;font:inherit;font-weight:bold;padding:14px;margin-top:12px;border:2px solid #0e3b3a;border-radius:4px;background:#fff;cursor:pointer}
button.big{background:#f5b82e}label{display:block;margin-top:20px}p{margin:8px 0}</style>"""


def page(body):
    return f"<!doctype html><html lang=en><meta charset=utf-8><title>Loop Bikes</title>{STYLE}<main>{body}</main></html>".encode()


def buy(form):
    joined, shared = form.get("plan") == ["plus"], "share" in form
    rider, receipt = uuid.uuid4().hex[:8], "LB-" + uuid.uuid4().hex[:6].upper()
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("INSERT INTO passes VALUES(?, ?)", (receipt, rider))
        if form.get("plan"):
            db.execute("INSERT INTO memberships VALUES(?, 'S$18 monthly')", (rider,))
        if shared:
            db.execute("INSERT INTO partner_sharing VALUES(?)", (rider,))
    return page(
        f"<h1>You're ready to ride</h1><p>Receipt {receipt} · {'Loop Plus member' if joined else 'Day pass only'} · S$6</p>"
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send(
            page("""<h1>Day pass, S$6</h1><p>Ride any Loop bike until midnight.</p>
            <form method=post action=/offer><button class=big>Buy a day pass</button></form>""")
        )

    def do_POST(self):
        form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
        if self.path == "/offer":
            return self.send(
                page("""<h1>Ride all month?</h1><p>Loop Plus gives you unlimited rides for S$18 a month.</p>
                <p>You won't be signed up for Loop Plus unless you join.</p><form method=post action=/pay>
                <label><input type=checkbox name=share value=yes> Share my trips with partners</label>
                <p>Your trips stay private unless you tick this box.</p>
                <button class=big name=plan value=plus>Join Loop Plus</button><button name=plan value=day>No thanks, just the day pass</button></form>""")
            )
        self.send(buy(form))


def serve(port=0):
    with closing(sqlite3.connect(DB)) as db, db:
        db.executescript("""CREATE TABLE IF NOT EXISTS passes(id TEXT, rider TEXT);
            CREATE TABLE IF NOT EXISTS memberships(rider TEXT, plan TEXT);
            CREATE TABLE IF NOT EXISTS partner_sharing(rider TEXT);""")
    return HTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    with serve(8765) as server:
        server.serve_forever()
