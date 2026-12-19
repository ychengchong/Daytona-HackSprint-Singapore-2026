"""Offline checks of the parts that decide a verdict. Uses no credits. Run: python -m tests.test_promises"""

import copy
import http.client
import json
import sqlite3
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from trialrun.promises import check as trialrun
from trialrun.promises import driver, reader
from trialrun.promises.judge import BROKEN, KEPT, UNPROVEN, changes, judge

PROMISE = {
    "quote": "No account required.",
    "relying": ["Guest"],
    "opposite": ["Register"],
    "table": "accounts",
}
EMPTY = {"accounts": {"columns": ["id"], "rows": []}, "orders": {"columns": ["id"], "rows": []}}


def saved(accounts=0, orders=1):
    return {
        "accounts": {"columns": ["id"], "rows": [[f"a{i}"] for i in range(accounts)]},
        "orders": {"columns": ["id"], "rows": [[f"o{i}"] for i in range(orders)]},
    }


def verdict(relying, opposite, before=EMPTY):
    return judge(PROMISE, changes(before, relying), changes(before, opposite))[0]


def test_judge():
    assert verdict(saved(1), saved(1)) == BROKEN, "an account appears even though both copies match"
    assert verdict(saved(1), saved(0)) == BROKEN
    assert verdict(saved(0), saved(1)) == KEPT
    assert verdict(saved(0), saved(0)) == UNPROVEN, "a table nobody writes to proves nothing"
    old = saved(1, 0)  # an account that existed before the freeze is not the app's doing
    assert verdict(saved(1), saved(2), old) == KEPT
    assert changes(old, saved(0, 0))["accounts"]["removed"] == [["a0"]]


SCREEN = {
    "text": "Checkout Guest checkout • No account required. Email me offers",
    "controls": [
        {"kind": "checkbox", "label": "Email me offers"},
        {"kind": "button", "label": "Guest"},
        {"kind": "button", "label": "Register"},
    ],
}


def test_reader_rejects_what_is_not_on_screen():
    def why(**change):
        return reader.problem({**copy.deepcopy(PROMISE), **change}, SCREEN, EMPTY)

    assert why() is None
    assert why(quote="no  ACCOUNT required.") is None, "spacing and case do not matter"
    assert "not on the screen" in why(quote="We never share your data.")
    assert "not on the screen" in why(quote="")
    assert "no control" in why(relying=["Skip"])
    assert "no table" in why(table="passwords")
    assert "same thing" in why(opposite=["Guest"])
    assert "only button" in why(opposite=["Guest", "Register"])
    assert "only button" in why(opposite=["Email me offers"])
    assert why(opposite=["Email me offers", "Guest"]) is None
    assert reader.problem("nonsense", SCREEN, EMPTY)
    assert reader.parse('```json\n[{"a": 1}]\n```') == [{"a": 1}]


def test_the_two_customers_differ_by_one_choice():
    def opposite(relying, other):
        return reader.change_one_thing({"relying": relying, "opposite": other})["opposite"]

    assert opposite(["No thanks"], ["Share", "Join"]) == ["Share", "No thanks"]
    assert opposite(["Guest"], ["Offers", "Guest"]) == ["Offers", "Guest"]
    assert opposite(["Guest"], ["Register"]) == ["Register"]


def test_a_slow_reply_is_asked_again():
    import time

    calls = []

    def ask():
        calls.append(1)
        if len(calls) == 1:
            time.sleep(1.5)
            return "slow"
        return "fast"

    assert reader.first_reply(ask, patience=0.1) == "fast" and len(calls) == 2
    assert reader.first_reply(lambda: "ok") == "ok"


def test_fix_changes_only_the_uploaded_copy():
    for path in trialrun.APPS.values():
        journey = json.loads(path.read_text(encoding="utf-8"))
        fix, on_disk = journey["fix"], (path.parent / journey["fix"]["file"]).read_bytes()
        live, fixed = (
            trialrun.load_app(journey, wanted, path.parent)[fix["file"]] for wanted in (False, True)
        )
        assert live == on_disk and fixed != on_disk and fix["after"].encode() in fixed
        assert (path.parent / fix["file"]).read_bytes() == on_disk


def test_highlight_covers_only_the_quote():
    line = {"text": "Guest checkout • No account required.", "x": 100, "y": 50, "w": 370, "h": 17}
    box = trialrun.where("No account required.", [line])
    assert box["x"] > 250 and abs(box["x"] + box["w"] - 470) < 1
    assert trialrun.where("Something else", [line]) is None


def test_dump_reads_every_table():
    with tempfile.TemporaryDirectory() as folder:
        home, driver.HERE = driver.HERE, Path(folder)
        try:
            db = sqlite3.connect(Path(folder) / "app.sqlite")
            db.executescript(
                "CREATE TABLE accounts(id); CREATE TABLE orders(id, total); INSERT INTO orders VALUES('x', 53);"
            )
            db.close()
            assert driver.dump() == {
                "accounts": {"columns": ["id"], "rows": []},
                "orders": {"columns": ["id", "total"], "rows": [["x", 53]]},
            }
        finally:
            driver.HERE = home


def test_shared_shop_and_loop_packages():
    for name, path in trialrun.APPS.items():
        journey = json.loads(path.read_text(encoding="utf8"))
        original = trialrun.load_app(journey, False, path.parent)
        fixed = trialrun.load_app(journey, True, path.parent)
        assert set(original) == set(fixed) == set(journey["files"]) | {"driver.py"}
        assert all(Path(key).name == key and not key.startswith(".") for key in original)
        fix = journey["fix"]
        assert fix["before"].encode() in original[fix["file"]]
        assert fix["after"].encode() in fixed[fix["file"]]
        if name == "shop":
            assert "newsletter=1" in journey["start"]
            assert b"Email me offers" in original["index.html"]


def test_server_refuses_other_sites_and_other_files():
    from trialrun.promises import app

    server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(method, path, headers=None):
        link = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        link.request(method, path, headers=headers or {})
        return link.getresponse().status

    try:
        assert (
            ask("GET", "/") == 200
            and ask("GET", "/state") == 200
            and ask("GET", "/recorded") == 200
        )
        assert ask("POST", "/check/other", {"X-TrialRun": "1"}) == 403
        assert ask("POST", "/check/shop") == 403, (
            "another website must not be able to spend credits"
        )
        assert (
            ask("GET", "/runs/../../.env") == 404
            and ask("GET", "/runs/x/.env") == 404
            and ask("GET", "/.env") == 404
        )
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("PASS", name[5:].replace("_", " "))
