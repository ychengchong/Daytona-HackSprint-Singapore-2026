"""Release checks use local Chromium, synthetic data and simulated cloud clients."""

import importlib.util
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing, contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

from playwright.sync_api import sync_playwright

from stores.loop import loop
from trialrun.common import ROOT
from trialrun.integrations import cloud
from trialrun.journey import dashboard, engine
from trialrun.promises import app, check


@contextmanager
def serving(server):
    with server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


class ReleaseTests(unittest.TestCase):
    def test_uploads_are_flat_and_scoped(self):
        for files in (cloud.JOURNEY_FILES, cloud.SMOKE_FILES):
            box = Mock()
            box.process.run.return_value.exit_code = 0
            with patch("builtins.print"):
                cloud.prepare(box, files)
            uploads = dict(call.args for call in box.fs.write_bytes.call_args_list)
            self.assertEqual(set(uploads), {"/tmp/" + name for name in files})
            for path, data in uploads.items():
                self.assertEqual(data, cloud.UPLOADS[Path(path).name].read_bytes())
                if path.endswith(".py"):
                    compile(data, path, "exec")
        for name in ("../.env", ".env", "/secrets.json"):
            with self.assertRaises(ValueError):
                check.load_app({"files": [name]}, False)

    def test_packaged_store_fixes(self):
        for name, path in check.APPS.items():
            journey = json.loads(path.read_text(encoding="utf8"))
            for fixed in (False, True):
                with self.subTest(app=name, fixed=fixed), tempfile.TemporaryDirectory() as tmp:
                    folder = Path(tmp)
                    for file, content in check.load_app(journey, fixed, path.parent).items():
                        (folder / file).write_bytes(content)
                    spec = importlib.util.spec_from_file_location(
                        "fixture", folder / journey["serve"]
                    )
                    fixture = importlib.util.module_from_spec(spec)
                    with patch.dict(os.environ, SHOP_DB=str(folder / "test.sqlite")):
                        spec.loader.exec_module(fixture)
                    with fixture.serve():
                        if name == "shop":
                            fixture.order(
                                {"run": "a" * 32, "mode": "silent", "signup": False, "sku": 0}
                            )
                            table = "accounts"
                        else:
                            fixture.buy({"plan": ["day"]})
                            table = "memberships"
                        with closing(sqlite3.connect(fixture.DB)) as db:
                            count = db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                            self.assertEqual(count, int(not fixed))

    def test_local_journey_with_scripted_model(self):
        def choose(provider, person, snap):
            label = ["Add Arc 01 to bag", "Checkout", "Continue as guest", "Pay S$53 (demo)"][
                len(snap["history"])
            ]
            return {"action": snap["controls"].index(label), "reason": "test"}

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(engine, "decide", choose),
            patch.object(engine, "review", return_value=""),
        ):
            folder = Path(tmp)
            engine.execute(folder, "silent", "NOSANA", "Local", ["James"])
            state = json.loads((folder / "state.json").read_text())
            self.assertEqual(state["before-James"]["status"], "Violation")
            self.assertEqual(state["after-James"]["status"], "Verified")

    def test_servers_and_offline_demo(self):
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            for handler, endpoint in ((dashboard.Handler, "/api"), (app.Handler, "/recorded")):
                with serving(ThreadingHTTPServer(("127.0.0.1", 0), handler)) as url:
                    self.assertTrue(page.goto(url).ok)
                    self.assertTrue(page.request.get(url + endpoint).json())
                    self.assertEqual(page.request.get(url + "/.env").status, 404)
                    page.goto("about:blank")
            with (
                patch.object(loop, "DB", str(Path(tmp) / "loop.sqlite")),
                serving(loop.serve()) as url,
            ):
                page.goto(url)
                page.get_by_text("Buy a day pass").click()
                page.get_by_text("No thanks, just the day pass").click()
                page.get_by_text("You're ready to ride").wait_for()
                with closing(sqlite3.connect(loop.DB)) as db:
                    # The deliberately broken version signs up a day-pass customer.
                    self.assertEqual(
                        db.execute("SELECT COUNT(*) FROM memberships").fetchone()[0], 1
                    )
            page.context.set_offline(True)
            page.goto((ROOT / "demos/TrialRun-TEAM.html").as_uri())
            journeys = page.frame_locator("#journeys")
            journeys.locator("#reveal").click()
            journeys.get_by_text("Explore all journeys", exact=False).wait_for()
            page.click("#two")
            proof = page.frame_locator("#proof")
            for store in ("shop", "loop"):
                proof.locator("select").first.select_option(store)
                proof.locator("#go").click()
                proof.locator("#go").filter(has_text="Show original release").wait_for()
            self.assertEqual(errors, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()
