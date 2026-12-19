"""The live TrialRun report. Run `python -m trialrun.promises` and it opens http://127.0.0.1:8900"""

import argparse
import json
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from daytona.v2 import DaytonaError

from . import check as trialrun

PORT = 8900
FOLDERS = (
    trialrun.RUNS,
    trialrun.SAMPLES,
)  # samples/ holds recorded runs in case the venue Wi-Fi fails
lock = threading.Lock()
state = {"busy": False, "report": None, "version": 0, "run": 0, "base": "checking"}


def work(app, fixed, run):
    """Run one check. The page can start the next one while this one is still deleting its sandboxes."""

    def show(report):
        with lock:
            if state["run"] == run:
                state.update(
                    report=report, busy=report["status"] == "running", version=state["version"] + 1
                )

    try:
        trialrun.check(fixed, show, app)
    except Exception as error:  # noqa: BLE001 - publish only the error type to the browser
        show(
            {
                "status": "ERROR",
                "error": type(error).__name__,
                "key": app,
                "fixed": fixed,
                "steps": [],
                "promises": [],
                "copies": [],
            }
        )


def warm():
    """Wake the base sandbox now, so the first click does not have to wait for it."""
    try:
        trialrun.need("DAYTONA_API_KEY")
        client = trialrun.daytona()
        trialrun.base_sandbox(client, print)
        if trialrun.sweep(client):
            print("Deleted sandboxes left over from an interrupted check")
        ready = "ready"
    except (RuntimeError, OSError, DaytonaError) as error:
        ready = f"unavailable: {type(error).__name__}"
    with lock:
        state.update(base=ready, version=state["version"] + 1)
    print("Daytona base sandbox:", ready, flush=True)


def recorded():
    """The newest finished run of each kind, for each app."""
    best = {}
    for folder in FOLDERS:
        for path in sorted(folder.glob("*/report.json"), reverse=True):
            report = json.loads(path.read_text(encoding="utf-8"))
            kind = (report.get("app"), report["status"])
            if report["status"] in ("BROKEN", "KEPT") and kind not in best:
                best[kind] = {k: report[k] for k in ("id", "app", "status", "started")}
    return [best[kind] for kind in sorted(best)]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, status=200, kind="application/json", cache="no-store"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        for name, value in (
            ("Content-Type", kind),
            ("Cache-Control", cache),
            ("Content-Length", str(len(body))),
        ):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            return self.reply(
                (trialrun.HERE / "report.html").read_bytes(), kind="text/html; charset=utf-8"
            )
        if path == "/state":
            with lock:
                return self.reply(dict(state))
        if path == "/apps":
            return self.reply(
                {
                    key: json.loads(file.read_text(encoding="utf-8"))["app"]
                    for key, file in trialrun.APPS.items()
                }
            )
        if path == "/recorded":
            return self.reply(recorded())
        match = re.fullmatch(r"/runs/([\w-]+)/((?:moment|copy-\d+)\.png|report\.json)", path)
        for folder in FOLDERS if match else ():
            file = folder / match[1] / match[2]
            if file.is_file():
                kind = "image/png" if file.suffix == ".png" else "application/json"
                return self.reply(
                    file.read_bytes(),
                    kind=kind,
                    cache="max-age=3600" if file.suffix == ".png" else "no-store",
                )
        self.reply({"error": "Not found"}, 404)

    def do_POST(self):
        # The custom header stops other websites from starting runs and spending your credits.
        wanted = re.fullmatch(r"/check/(\w+)(/fixed)?", self.path)
        if not wanted or wanted[1] not in trialrun.APPS or self.headers.get("X-TrialRun") != "1":
            return self.reply({"error": "Not allowed"}, 403)
        with lock:
            if state["busy"]:
                return self.reply({"error": "A check is already running"}, 409)
            run = state["run"] + 1
            state.update(busy=True, report=None, run=run, version=state["version"] + 1)
        threading.Thread(target=work, args=(wanted[1], bool(wanted[2]), run), daemon=True).start()
        self.reply({"ok": True}, 202)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--warm",
        action="store_true",
        help="Prepare Daytona and clean up stale forks on startup (uses credits)",
    )
    parser.add_argument("--no-open", action="store_true", help="do not open a browser tab")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        url = f"http://127.0.0.1:{PORT}"
        print(f"TrialRun is at {url}  (Ctrl+C stops it)", flush=True)
        if args.warm:
            threading.Thread(target=warm, daemon=True).start()
        else:
            state["base"] = "on demand"
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped. Check Daytona for leftover forks after an interruption.")


if __name__ == "__main__":
    main()
