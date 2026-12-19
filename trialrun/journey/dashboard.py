"""Local dashboard. Only preselected scenarios, public artifacts and fixed workers."""

import base64
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .engine import LOCK, PEOPLE, ROOT, RUNS, cloud, create, execute

PAGE = Path(__file__).with_name("dashboard.html")
ACTIVE = None


def read(run):
    if not re.fullmatch("[0-9a-f]{12}", run):
        raise ValueError()
    with LOCK:
        state = json.loads((RUNS / run / "state.json").read_text())
    return state


def catalog():
    items = []
    for path in RUNS.glob("*/state.json"):
        try:
            s = read(path.parent.name)
            items.append(
                {k: s[k] for k in ("id", "started", "scene", "runtime", "stage", "done", "names")}
            )
        except (OSError, ValueError, KeyError):
            continue
    return {
        "runs": sorted(items, key=lambda x: x["started"], reverse=True),
        "active": ACTIVE,
        "people": PEOPLE,
        "qwen": cloud.qwen_enabled() and not cloud.missing("QWEN"),
        "nosana": not cloud.missing("NOSANA"),
        "daytona": not cloud.missing("DAYTONA"),
    }


def start(payload):
    global ACTIVE
    with LOCK:
        if ACTIVE:
            raise RuntimeError()
        root, args = create(
            payload["scene"], payload["provider"], payload["runtime"], payload["shopper"]
        )
        ACTIVE = root.name

        def run():
            global ACTIVE
            try:
                execute(*args)
            except Exception as exc:  # noqa: BLE001 - report a failed background job without raw provider errors
                from .engine import update

                update(root, failure=type(exc).__name__, stage="Partial", done=True)
            finally:
                with LOCK:
                    ACTIVE = None

        threading.Thread(target=run).start()
        return {"id": root.name}


def pack(run):
    data = read(run)
    if not data["done"]:
        raise ValueError()
    for phase in ("before", "after"):
        for name in data["names"]:
            for step in data.get(phase + "-" + name, {}).get("steps", []):
                image = step["image"]
                if not re.fullmatch(r"(before|after)-(Alex|James|Sarah)-\d+\.jpg", image):
                    raise ValueError()
                step["image"] = (
                    "data:image/jpeg;base64,"
                    + base64.b64encode((RUNS / run / image).read_bytes()).decode()
                )
    return data


def export(*ids):
    data = [pack(run) for run in ids]
    page = PAGE.read_text(encoding="utf-8-sig")
    return page.replace("/*RECORD*/null", json.dumps(data).replace("<", r"\u003c")).encode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, content, kind="application/json", code=200, download=False):
        body = content if isinstance(content, bytes) else json.dumps(content).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="TrialRun-demo.html"')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionError, BrokenPipeError):
            pass

    def host_ok(self):
        return self.headers.get("Host") in (
            f"127.0.0.1:{self.server.server_port}",
            f"localhost:{self.server.server_port}",
        )

    def do_GET(self):
        if not self.host_ok():
            return self.send({}, code=403)
        path = urlsplit(self.path).path
        try:
            if path == "/":
                return self.send(PAGE.read_bytes(), "text/html; charset=utf-8")
            if path == "/api":
                return self.send(catalog())
            m = re.fullmatch(
                r"/api/([0-9a-f]{12})(?:/(download|(?:before|after)-(?:Alex|Sarah|James)-\d+\.jpg))?",
                path,
            )
            if m:
                run, key = m.groups()
                if key == "download":
                    return self.send(export(run), "text/html; charset=utf-8", download=True)
                if key:
                    return self.send((RUNS / run / key).read_bytes(), "image/jpeg")
                return self.send(read(run))
        except (ValueError, OSError):
            pass
        self.send({}, code=404)

    def do_POST(self):
        if (
            self.path != "/api"
            or not self.host_ok()
            or self.headers.get("Origin") != "http://" + self.headers["Host"]
            or self.headers.get_content_type() != "application/json"
        ):
            return self.send({}, code=403)
        try:
            n = int(self.headers["Content-Length"])
            if not 0 < n < 1024:
                raise ValueError()
            result = start(json.loads(self.rfile.read(n)))
        except RuntimeError:
            return self.send({"error": "A run is already in progress."}, code=409)
        except (TypeError, ValueError, KeyError):
            return self.send({"error": "Check the selected provider and settings."}, code=400)
        self.send(result, code=202)


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "export":
        (ROOT / "exports").mkdir(exist_ok=True)
        (ROOT / "exports" / "TrialRun-demo.html").write_bytes(export(*sys.argv[2:]))
    else:
        with ThreadingHTTPServer(("127.0.0.1", 8787), Handler) as http:
            print("TrialRun dashboard  http://127.0.0.1:8787", flush=True)
            if "--open" in sys.argv:
                import webbrowser

                threading.Timer(0.4, webbrowser.open, args=("http://127.0.0.1:8787/",)).start()
            http.serve_forever()


if __name__ == "__main__":
    main()
