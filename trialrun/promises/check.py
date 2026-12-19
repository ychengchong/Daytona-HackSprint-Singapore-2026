"""TrialRun: checks whether an app does what it tells its customers.

  python -m trialrun.promises.check            check FORM Audio
  python -m trialrun.promises.check --fixed    check it with the one-line fix from journey.json applied
  python -m trialrun.promises.check --app loop check a different app (listed in APPS below)
  python -m trialrun.promises.check --chat     print only a short summary, for a team chat or an agent
  python -m trialrun.promises.check prepare    get the Daytona base sandbox ready ahead of time
  python -m trialrun.promises.check alook      print instructions to paste into an Alook agent

Exit code: 0 every promise kept, 1 a promise was broken, 2 could not tell.
"""

import argparse
import hashlib
import json
import os
import shlex
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from daytona.v2 import DaytonaError
from dotenv import load_dotenv

from trialrun.common import ROOT

from .judge import BROKEN, KEPT, UNPROVEN, changes, judge
from .reader import read_promises

HERE = Path(__file__).resolve().parent
RUNS = ROOT / "runs/promises"
SAMPLES = ROOT / "demos/samples"
APPS = {"shop": ROOT / "stores/form/journey.json", "loop": ROOT / "stores/loop/journey.json"}
BASE_NAME = "trialrun-base-1"  # one shared sandbox with a browser installed. Every run works on a fork of it.
ROOM = "/opt/trialrun"
STEPS = [
    ("start", "Start a clean sandbox"),
    ("walk", "Walk to the moment of choice"),
    ("read", "Read the promises on screen"),
    ("fork", "Freeze and fork the live app"),
    ("act", "Choose differently in each copy"),
    ("judge", "Compare what was saved"),
]

load_dotenv(ROOT / ".env", interpolate=False)


def need(*names):
    missing = [
        n for n in names if not os.getenv(n, "").strip() or os.environ[n].startswith("paste-")
    ]
    if missing:
        raise RuntimeError("Missing from .env: " + ", ".join(missing))


# ---------------------------------------------------------------- Daytona


def daytona():
    from daytona import Daytona

    return Daytona()


def shell(box, command, seconds=60):
    done = box.process.run(command, execution_timeout=seconds, timeout=seconds + 15)
    if done.exit_code != 0:
        raise RuntimeError(
            f"Sandbox command failed ({done.exit_code}): {(done.stderr or done.stdout or '')[-600:].strip()}"
        )
    return done.stdout or ""


def wake(box, seconds=60):
    """Daytona pauses a persistent sandbox after about 5 minutes. Bring it back, browser and all."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        box.refresh_data()
        state = str(getattr(box.state, "value", box.state)).lower()
        if state == "started":
            return box
        if state == "paused":
            box.resume()
        elif state == "stopped":
            box.start()
        else:
            time.sleep(0.5)
    raise RuntimeError(f"Sandbox {box.id} is still {state}")


def base_sandbox(client, say=lambda text: None):
    """Find the shared base by name, or build it once (about 45 seconds)."""
    found = client.v2.find_by_name(
        BASE_NAME
    )  # quicker than create(), which waits a minute for a paused sandbox
    box = wake(
        found[0]
        if found
        else client.v2.create(
            persistent=True, name=BASE_NAME, labels={"app": "trialrun", "role": "base"}
        )
    )
    if box.process.run(f"test -f {ROOM}/ready", execution_timeout=15, timeout=30).exit_code == 0:
        return box
    say("First run: installing a browser in the base sandbox, about 45 seconds")
    from importlib.metadata import version

    shell(
        box,
        f"mkdir -p {ROOM}/app && cd {ROOM} && python3 -m venv env && env/bin/pip install -q playwright=={version('playwright')}",
        150,
    )
    shell(
        box,
        "python3 -c \"import ctypes; ctypes.CDLL('libatomic.so.1')\" 2>/dev/null || { [ \"$(id -u)\" = 0 ] && S= || S='sudo -n'; "
        "$S apt-get update -qq && $S apt-get install -y -qq libatomic1; } >/dev/null",
        150,
    )
    shell(
        box,
        f"cd {ROOM} && env/bin/python -m playwright install --with-deps chromium --only-shell && touch ready",
        200,
    )
    return box


def fork(box):
    """Copy a live sandbox, memory and running processes included."""
    from daytona.v2 import ConflictError

    for attempt in range(12):
        try:
            return box.fork()
        except ConflictError:  # paused after a few minutes, or a teammate is forking it right now
            if attempt == 11:
                raise
            time.sleep(0.5)
            wake(box)


def sweep(client, minutes=10):
    """Delete copies left behind by a check that was interrupted. Recent ones may be a teammate's live check."""
    old = [
        b
        for b in client.v2.iter()
        if (b.name or "").startswith(BASE_NAME + "-fork")
        and (datetime.now(UTC) - b.created_at).total_seconds() > minutes * 60
    ]
    for box in sorted(old, key=lambda b: -len(b.name)):  # copies of copies first
        box.delete()
    return len(old)


def drive(box, command, *args):
    call = " ".join(
        [f"cd {ROOM}/app && {ROOM}/env/bin/python driver.py", command]
        + [shlex.quote(json.dumps(a)) for a in args]
    )
    result = json.loads(shell(box, call, 60).strip().splitlines()[-1])
    result["png"] = box.fs.read_bytes(f"{ROOM}/app/shot.png")
    return result


# ---------------------------------------------------------------- the check


def load_app(journey, fixed, folder=APPS["shop"].parent):
    for name in journey["files"]:
        if (
            not name
            or name.startswith(".")
            or "/" in name
            or "\\" in name
            or Path(name).suffix not in {".py", ".html", ".json"}
            or (folder / name).resolve().parent != folder.resolve()
        ):
            raise ValueError("Expected a local store source file")
    files = {name: (folder / name).read_bytes() for name in journey["files"]}
    files["driver.py"] = (HERE / "driver.py").read_bytes()
    fix = journey.get("fix")
    if fixed and fix:
        source = files[fix["file"]].decode("utf-8")
        if fix["before"] in source:
            files[fix["file"]] = source.replace(fix["before"], fix["after"], 1).encode("utf-8")
        elif fix["after"] not in source:
            raise RuntimeError(f"The fix in journey.json does not match {fix['file']}")
    return files


def where(quote, lines):
    """The box around a quote on the screenshot, so the report can highlight it."""
    from .reader import squash

    hits = [
        l for l in lines if squash(quote) in squash(l["text"]) or squash(l["text"]) in squash(quote)
    ]
    if not hits:
        return None
    hit = max(hits, key=lambda l: len(l["text"]))
    start = squash(hit["text"]).find(squash(quote))
    left, width = hit["x"], hit["w"]
    if start > 0:  # the quote is only the end of a longer line
        share = start / len(squash(hit["text"]))
        left, width = left + width * share, width * len(squash(quote)) / len(squash(hit["text"]))
    return {"x": left, "y": hit["y"], "w": width, "h": hit["h"]}


def check(fixed=False, update=lambda report: None, app="shop"):
    """Run one full check. `update` is called with the report each time it changes."""
    need("DAYTONA_API_KEY", "NOSANA_API_KEY", "NOSANA_MODEL")
    journey = json.loads(APPS[app].read_text(encoding="utf-8"))
    files = load_app(journey, fixed, APPS[app].parent)
    began, lock = time.time(), threading.Lock()
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{app}" + ("-fixed" if fixed else "")
    folder = RUNS / run_id
    folder.mkdir(parents=True, exist_ok=True)
    report = {
        "id": run_id,
        "key": app,
        "app": journey["app"],
        "fixed": fixed,
        "fix": journey.get("fix"),
        "status": "running",
        "started": datetime.now().isoformat(timespec="seconds"),
        "seconds": 0,
        "error": None,
        "note": "",
        "code": hashlib.sha256(b"".join(files[n] for n in journey["files"])).hexdigest()[:7],
        "steps": [{"key": k, "title": t, "state": "waiting", "seconds": None} for k, t in STEPS],
        "moment": None,
        "reader": None,
        "promises": [],
        "dropped": [],
        "copies": [],
        "deleted": 0,
    }

    def save(**extra):
        with lock:
            report.update(extra, seconds=round(time.time() - began, 1))
            text = json.dumps(report)
        update(json.loads(text))
        return text

    class Step:
        def __init__(self, key):
            self.row = next(s for s in report["steps"] if s["key"] == key)

        def start(self):
            self.t = time.time()
            self.row["state"] = "running"
            save()

        def finish(self):
            self.row.update(state="done", seconds=round(time.time() - self.t, 1))
            save()

        __enter__ = start

        def __exit__(self, kind, *_):
            if not kind:
                self.finish()

    client, live = daytona(), []
    forker, players = ThreadPoolExecutor(1), ThreadPoolExecutor(8)
    try:
        with Step("start"):
            base = base_sandbox(client, lambda text: save(note=text))
            work = fork(base)
            live.append(work)
            with ThreadPoolExecutor(len(files)) as pool:
                list(
                    pool.map(
                        lambda f: work.fs.write_bytes(f"{ROOM}/app/{f[0]}", f[1]), files.items()
                    )
                )
            save(note="")

        with Step("walk"):
            moment = drive(work, "open", journey)
            (folder / "moment.png").write_bytes(moment["png"])
            report["moment"] = {
                "png": "moment.png",
                "sandbox": work.id,
                "width": moment["screen"]["width"],
                "height": moment["screen"]["height"],
                "controls": moment["screen"]["controls"],
                "saved": {t: len(v["rows"]) for t, v in moment["saved"].items()},
            }

        def make():
            t = time.time()
            box = fork(work)
            live.append(box)
            return box, round(time.time() - t, 1)

        # The sandbox being copied is never touched again, so every copy begins at the same frozen moment.
        # Daytona makes one fork of a sandbox at a time, so `forker` has one worker. Every promise needs at
        # least two copies, so the first two are made while the AI is still reading.
        forking, acting = Step("fork"), Step("act")
        forking.start()
        forks = [forker.submit(make) for _ in range(2)]

        with Step("read"):
            promises, dropped, info = read_promises(
                journey["app"], moment["screen"], moment["saved"], moment["png"]
            )
            for p in promises:
                p.update(box=where(p["quote"], moment["screen"]["lines"]), verdict=None, reason="")
            choices = []
            for p in promises:
                for side in ("relying", "opposite"):
                    if p[side] not in choices:
                        choices.append(p[side])
            report.update(
                promises=promises,
                dropped=dropped,
                reader=info,
                copies=[
                    {
                        "choice": c,
                        "state": "forking",
                        "sandbox": None,
                        "png": None,
                        "seconds": None,
                        "receipt": "",
                        "changes": None,
                    }
                    for c in choices
                ],
            )

        def play(copy, box):
            copy["state"] = "choosing"
            save()
            end = drive(box, "act", journey, copy["choice"])
            name = f"copy-{report['copies'].index(copy) + 1}.png"
            (folder / name).write_bytes(end["png"])
            receipt = next(
                (l["text"] for l in end["screen"]["lines"] if l["text"].startswith("Receipt")),
                journey["finished"],
            )
            copy.update(
                state="done",
                png=name,
                receipt=receipt,
                changes=changes(moment["saved"], end["saved"]),
            )
            save()

        forks += [forker.submit(make) for _ in choices[2:]]
        plays = []
        for copy, job in zip(report["copies"], forks):
            box, seconds = job.result()
            copy.update(sandbox=box.id, state="forked", seconds=seconds)
            if not plays:
                acting.start()
            plays.append(players.submit(play, copy, box))  # each copy chooses as soon as it exists
        forking.finish()
        for job in plays:
            job.result()
        acting.finish()

        with Step("judge"):
            found = {json.dumps(c["choice"]): c["changes"] for c in report["copies"]}
            for p in promises:
                p["verdict"], p["reason"] = judge(
                    p, found[json.dumps(p["relying"])], found[json.dumps(p["opposite"])]
                )
        verdicts = [p["verdict"] for p in promises]
        save(status=BROKEN if BROKEN in verdicts else KEPT if set(verdicts) == {KEPT} else UNPROVEN)
    except Exception as error:  # noqa: BLE001 - preserve the failed run without serializing secrets
        for step in report["steps"]:
            if step["state"] == "running":
                step["state"] = "failed"
        save(status="ERROR", error=type(error).__name__, note="")
    finally:
        for pool in (forker, players):
            pool.shutdown(wait=True, cancel_futures=True)  # so that no late fork is left behind

        def remove(box):
            try:
                box.delete()
                return 1
            except (DaytonaError, OSError) as error:
                print(f"Could not delete sandbox {box.id}: {type(error).__name__}", file=sys.stderr)
                return 0

        copies, parents = live[1:], live[:1]
        with ThreadPoolExecutor(8) as pool:
            gone = sum(pool.map(remove, copies))
        total = report["seconds"]  # cleaning up is not part of the check
        report["deleted"] = gone + sum(map(remove, parents))
        save()
        report["seconds"] = total
        (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        update(json.loads(json.dumps(report)))
    return report


# ---------------------------------------------------------------- command line


def summary(report):
    """A few lines for a team chat."""
    if report["status"] == "ERROR":
        return f"TrialRun could not finish checking {report['app']}: {report['error']}"
    head = {
        BROKEN: "this release breaks a promise to customers. Do not ship.",
        KEPT: "every promise checked was kept.",
        UNPROVEN: "no broken promise found, but not everything could be proven.",
    }[report["status"]]
    lines = [f"TrialRun on {report['app']}: {head}"]
    for p in report["promises"]:
        lines.append(
            f'- {p["verdict"]}: "{p["quote"]}" Choice: {" + ".join(p["relying"])}. {p["reason"]}'
        )
    lines.append(
        f"{len(report['copies'])} live copies compared in {report['seconds']:.0f}s. Code {report['code']}."
    )
    return "\n".join(lines)


ALOOK = """You are Promise Keeper. You tell the team whether a release does what it tells customers.

When someone asks if the shop is safe to ship, run this command from the repository root and wait for it:

    "{python}" -m trialrun.promises.check --chat

Post its output word for word. Exit code 0 means every promise was kept, 1 means a promise is broken,
2 means it could not tell. If a promise is broken, say clearly that the release should not ship.
To check the fix, add --fixed to the same command. To check Loop Bikes instead of the shop, add --app loop.
Never guess a verdict and never edit the shop yourself: only report what TrialRun printed."""


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "command", nargs="?", choices=["check", "prepare", "alook"], default="check"
    )
    parser.add_argument("--app", choices=APPS, default="shop")
    parser.add_argument("--fixed", action="store_true")
    parser.add_argument("--chat", action="store_true")
    args = parser.parse_args()
    if args.command == "prepare":
        need("DAYTONA_API_KEY")
        began = time.time()
        box = base_sandbox(daytona(), print)
        print(f"Base sandbox {box.id} is ready ({time.time() - began:.0f}s).")
        return 0
    if args.command == "alook":
        print(ALOOK.format(python=sys.executable))
        return 0
    shown = {}

    def progress(report):
        for step in report["steps"]:
            if step["state"] in ("done", "failed") and step["key"] not in shown:
                shown[step["key"]] = True
                took = "" if step["seconds"] is None else f" ({step['seconds']}s)"
                print(f"  {step['state']:<6} {step['title']}{took}", flush=True)

    report = check(args.fixed, (lambda r: None) if args.chat else progress, args.app)
    print(("" if args.chat else "\n") + summary(report))
    return {KEPT: 0, BROKEN: 1}.get(report["status"], 2)


if __name__ == "__main__":
    sys.exit(main())
