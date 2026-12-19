import json
import sqlite3
import tempfile
import threading
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

from stores.form import shop
from trialrun.verification.verify import verdict


def check():
    with tempfile.TemporaryDirectory() as d:
        shop.DB = d + "/test.sqlite"
        server = shop.serve()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = "http://127.0.0.1:" + str(server.server_port)

        def send(obj):
            req = urllib.request.Request(
                url + "/order",
                data=json.dumps(obj).encode(),
                headers={"Content-Type": "application/json"},
            )
            try:
                with urllib.request.urlopen(req) as res:
                    return json.load(res)["receipt"]
            except urllib.error.HTTPError as e:
                return e.code

        try:
            assert b"FORM / Audio" in urllib.request.urlopen(url).read()
            assert len(json.load(urllib.request.urlopen(url + "/products.json"))) == 6
            for mode, reg, n in [
                ("wall", False, 0),
                ("wall", True, 1),
                ("guest", False, 0),
                ("silent", False, 1),
            ]:
                run = uuid.uuid4().hex
                data = {"run": run, "mode": mode, "signup": reg, "sku": 0}
                with ThreadPoolExecutor(4) as ex:
                    responses = list(ex.map(send, [data] * 4))
                assert len(set(responses)) == 1
                ev = shop.evidence(run)
                assert ev["accounts_created"] == n
                if mode == "wall" and not reg:
                    assert responses[0] == 400 and not ev["order"]
                else:
                    assert ev["order"] == (responses[0], 0, 53, run if n else None, mode)
                    assert send(dict(data, sku=1)) == 400
                    assert send(dict(data, signup=not reg)) == 400
                print("PASS", mode, reg)
            for k, v in [
                ("sku", -1),
                ("sku", 6),
                ("mode", "other"),
                ("signup", "true"),
                ("run", "garbage"),
            ]:
                assert send(dict(data, **{k: v})) == 400
            print("PASS: validation, delivery amount, idempotency and account checks")
            choice = {
                "run": uuid.uuid4().hex,
                "mode": "guest",
                "signup": False,
                "sku": 0,
                "newsletter": True,
            }
            assert send(dict(choice, newsletter="true")) == 400
            receipt = send(choice)
            assert isinstance(receipt, str) and send(choice) == receipt
            assert send(dict(choice, newsletter=False)) == 400
            with closing(sqlite3.connect(shop.DB)) as db:
                assert db.execute("SELECT id FROM subscribers").fetchall() == [(choice["run"],)]
            assert shop.evidence(choice["run"])["accounts_created"] == 0
            print("PASS: independent newsletter consent and duplicate requests")
            # Keep the same guest choice while changing only the database evidence.
            with closing(sqlite3.connect(shop.DB, isolation_level=None)) as db:
                db.execute("UPDATE orders SET mode='guest' WHERE run=?", (run,))
                assert verdict(shop.evidence(run)) == "VIOLATED"
                db.execute("UPDATE orders SET account=NULL WHERE run=?", (run,))
                assert verdict(shop.evidence(run)) == "VIOLATED"
                db.execute("DELETE FROM accounts WHERE id=?", (run,))
                assert verdict(shop.evidence(run)) == "KEPT"
                db.execute("UPDATE orders SET account=? WHERE run=?", (run, run))
                assert verdict(shop.evidence(run)) == "VIOLATED"
            assert verdict(shop.evidence(uuid.uuid4().hex)) == "NO ORDER"
            print("PASS: run-specific verdict checks both account evidence sources independently")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    check()
