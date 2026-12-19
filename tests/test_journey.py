"""Offline regression checks for the controller, evidence and release dashboard."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from stores.form import shop
from trialrun.journey import dashboard, engine, worker


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        db = patch.object(shop, "DB", str(Path(directory.name) / "test.sqlite"))
        db.start()
        self.addCleanup(db.stop)
        shop.init()
        self.run_id = "a" * 32

    def checkout(self, mode="guest", signup=False):
        receipt = shop.order({"run": self.run_id, "sku": 0, "signup": signup, "mode": mode})
        return f"Receipt {receipt} Guest checkout S$53"

    def audit(self, text, name="James"):
        return worker.audit(self.run_id, worker.PEOPLE[name], text, "Arc 01", False)

    def test_checksum(self):
        text = self.checkout()
        self.assertEqual(self.audit(text)["status"], "Verified")
        for changed in [text.replace("53", "530"), text.replace("FM-", "XX-")]:
            self.assertEqual(self.audit(changed)["status"], "Mismatch")
        self.assertEqual(self.audit(text, "Sarah")["status"], "Mismatch")

    def test_verdict_without_mode(self):
        text = self.checkout("silent")
        with closing(sqlite3.connect(shop.DB, isolation_level=None)) as db:
            db.execute("update orders set mode='guest',account=NULL")
            self.assertEqual(self.audit(text)["status"], "Violation")
            db.execute("delete from accounts")
            db.execute("update orders set account='unexpected'")
            self.assertEqual(self.audit(text)["status"], "Violation")
            db.execute("update orders set account=NULL")
            self.assertEqual(self.audit(text)["status"], "Verified")
            db.execute("update orders set run='different'")
            self.assertEqual(self.audit(text)["status"], "Mismatch")

    def test_extra_order_and_account(self):
        text = self.checkout()
        shop.order({"run": "b" * 32, "sku": 1, "signup": True, "mode": "guest"})
        self.assertEqual(self.audit(text)["status"], "Mismatch")


class PolicyTests(unittest.TestCase):
    def test_visibility(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.set_content(
                "<main>Total S$53<button>Pay S$53 (demo)</button>"
                "<button>Register &amp; continue</button>"
                "<button>Back to shop</button></main>"
            )
            labels = worker.observe(page, worker.PEOPLE["Sarah"])[1]
            self.assertEqual(labels, ["Back to shop"])
            labels = worker.observe(page, worker.PEOPLE["James"])[1]
            self.assertNotIn("Register & continue", labels)
            page.set_content("<main><button>Pay S$51 (demo)</button></main>")
            self.assertEqual(worker.observe(page, worker.PEOPLE["Sarah"])[1], [])
            browser.close()

    def test_out_of_range(self):
        snap = {
            "text": "Headphones",
            "controls": ["Buy"],
            "history": [],
            "mode": "SECRET_FIXTURE",
            "run": "PRIVATE_ID",
        }
        with patch.object(
            engine.cloud, "chat", return_value='{"action":4,"reason":"unknown"}'
        ) as call:
            with self.assertRaises(ValueError):
                engine.decide("NOSANA", worker.PEOPLE["James"], snap)
            self.assertEqual(call.call_count, 2)
            prompt = call.call_args.args[1]
            self.assertNotIn("SECRET_FIXTURE", prompt)
            self.assertNotIn("PRIVATE_ID", prompt)

    def test_input_bounds(self):
        for args in [
            ("https://example.org",),
            ("wall", "unknown"),
            ("silent", "NOSANA", "other"),
            ("silent", "NOSANA", "Local", "../"),
            ("silent", []),
        ]:
            with self.assertRaises(ValueError):
                engine.create(*args)
        with self.assertRaises(ValueError):
            dashboard.read("../.env")

    def test_daytona_cleanup_on_failure(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch("daytona.Daytona") as client,
            patch.object(engine.cloud, "prepare", side_effect=TimeoutError),
        ):
            box = client.return_value.v2.create.return_value
            box.id = "fake"
            root = Path(d)
            engine.execute(root, "wall", "NOSANA", "Daytona", ["James"])
            box.delete.assert_called_once()
            self.assertEqual(json.loads((root / "state.json").read_text())["stage"], "Partial")


if __name__ == "__main__":
    unittest.main()
