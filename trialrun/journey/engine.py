"""TrialRun controller. Models see visible shop text and allowed controls only."""

import base64
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from concurrent import futures

from daytona.v2 import DaytonaError
from daytona.v2 import FileNotFoundError as DaytonaFileMissing

from trialrun.common import ROOT, setting
from trialrun.integrations import cloud

from .worker import PEOPLE, publish

RUNS = ROOT / "runs"
RUNS.mkdir(exist_ok=True)
LOCK = threading.RLock()


def update(folder, **changes):
    with LOCK:
        f = folder / "state.json"
        state = json.loads(f.read_text()) if f.exists() else {}
        state.update(changes)
        publish(f, state)


def decide(provider, person, snap):
    visible = {k: snap[k] for k in ("text", "history")}
    visible["allowed"] = dict(enumerate(snap["controls"]))
    visible["remaining"] = person["limit"] - len(snap["history"])
    prompt = (
        "You are a shopper buying one pair of headphones. Prefer Arc 01 if affordable. "
        "A cheaper substitute is allowed when needed. Remember fees from earlier screens. "
        "Prefer guest checkout if available. Registration is allowed only if signup is true. "
        "The budget is a hard limit in SGD including delivery. Every click costs one action. "
        "Choose the next single allowed control by its integer index. Use -1 only if impossible. "
        'Reply in JSON only {"action": integer, "reason": "under 10 words"}. '
        + json.dumps([person, visible])
        + " /no_think"
    )
    for _ in range(2):
        reply = cloud.qwen_chat(prompt) if provider == "QWEN" else cloud.chat(provider, prompt)
        try:
            obj = json.loads(reply[reply.index("{") : reply.rindex("}") + 1])
            action = obj["action"]
            if (
                type(action) == int
                and -1 <= action < len(snap["controls"])
                and isinstance(obj.get("reason"), str)
                and obj["reason"].strip()
            ):
                return {"action": action, "reason": str(obj["reason"])[:140]}
        except (ValueError, KeyError, TypeError):
            pass
        prompt += " Invalid format. Return only a valid JSON object."
    raise ValueError("Invalid model choice")


def review(rows):
    facts = []
    for row in rows:
        if row.get("result"):
            result = row["result"]
            facts.append(
                dict(
                    name=row["name"],
                    phase=row["phase"],
                    actions=[x["label"] for x in row["history"]],
                    **{k: result.get(k) for k in ("status", "accounts", "detail", "total")},
                )
            )
    if not facts:
        return ""
    return cloud.chat(
        "NOSANA",
        "Review synthetic checkout evidence independently. In at most 45 words, "
        "identify the most important observed issue, cite a shopper and step if available, "
        "and suggest a fix. Never invent facts or override database results. "
        + json.dumps(facts)
        + " /no_think",
    )[:550]


def run_one(root, name, phase, scene, provider, box=None):
    uid = phase + "-" + name
    folder = root / uid
    folder.mkdir(exist_ok=True)
    steps = []
    row = {
        "name": name,
        "phase": phase,
        "scene": scene,
        "status": "Starting",
        "steps": steps,
        "history": [],
    }
    update(root, **{uid: row})
    proc = None
    remote = "/tmp/" + root.name + uid
    pool = None
    try:
        if box:
            pool = futures.ThreadPoolExecutor(1)
            job = pool.submit(
                box.process.run,
                f"cd /tmp && env/bin/python worker.py {remote} {name} {scene}",
                execution_timeout=240,
                timeout=255,
            )
        else:
            env = {
                k: v for k, v in os.environ.items() if not k.endswith(("_KEY", "_TOKEN", "_SECRET"))
            }
            proc = subprocess.Popen(
                [sys.executable, "-m", "trialrun.journey.worker", str(folder), name, scene],
                cwd=ROOT,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
        for i in range(PEOPLE[name]["limit"] + 2):
            file = f"step{i}.json"
            end = time.monotonic() + 45
            while True:
                if box:
                    try:
                        raw = box.fs.read_bytes(remote + "/" + file)
                        break
                    except (OSError, DaytonaFileMissing):
                        if job.done():
                            job.result()
                            raw = box.fs.read_bytes(remote + "/" + file)
                            break
                elif (folder / file).exists():
                    raw = (folder / file).read_bytes()
                    break
                elif proc.poll() is not None:
                    print(name, proc.stderr.read().decode(errors="replace")[-450:], flush=True)
                    raise RuntimeError("Browser exited")
                if time.monotonic() > end:
                    raise TimeoutError()
                time.sleep(0.65 if box else 0.14)
            snap = json.loads(raw)
            image = f"{uid}-{i}.jpg"
            (root / image).write_bytes(base64.b64decode(snap.pop("image")))
            steps.append(
                {
                    "image": image,
                    "title": snap["title"],
                    "elapsed": snap["elapsed"],
                    "total": snap.get("amount"),
                }
            )
            row.update(history=snap["history"], status="Thinking")
            if not box:
                # The JPEG is saved separately. Keep just the page metadata on disk.
                publish(folder / file, snap)
            if "result" in snap:
                row.update(result=snap["result"], status=snap["result"]["status"])
                update(root, **{uid: row})
                break
            update(root, **{uid: row})
            choice = decide(provider, PEOPLE[name], snap)
            steps[-1]["choice"] = choice["reason"]
            file = f"choice{i}.json"
            if box:
                box.fs.write_bytes(remote + "/" + file, json.dumps(choice).encode(), atomic=True)
            else:
                publish(folder / file, choice)
    except Exception as e:  # noqa: BLE001 - record partial results at the worker boundary
        row.update(status="Error", error=type(e).__name__ + " " + str(getattr(e, "code", "") or ""))
        update(root, **{uid: row})
        print(name, phase, row["error"], flush=True)
    finally:
        if proc:
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            proc.stderr.close()
        if pool:
            pool.shutdown(wait=False)
    return row


def execute(root, scene, provider, runtime, names):
    box = None
    rows = []
    try:
        if runtime == "Daytona":
            update(root, stage="Provisioning Daytona")
            from daytona import Daytona, DaytonaConfig

            client = Daytona(DaytonaConfig(api_key=setting("DAYTONA_API_KEY")))
            box = client.v2.create()
            update(root, sandbox=box.id, stage="Installing Chromium")
            cloud.prepare(box, cloud.JOURNEY_FILES)
        with futures.ThreadPoolExecutor(3) as executor:
            for phase, mode in [("before", scene), ("after", "guest")]:
                update(root, stage="Running " + phase)
                jobs = [
                    executor.submit(run_one, root, n, phase, mode, provider, box) for n in names
                ]
                rows.extend(job.result() for job in jobs)
                if all(r["status"] == "Error" for r in rows):
                    break
    except Exception as e:  # noqa: BLE001 - record partial results at the worker boundary
        update(root, failure=type(e).__name__)
    finally:
        if box:
            try:
                box.delete()
                update(root, cleanup="Deleted")
            except (DaytonaError, OSError):
                update(root, cleanup="Check Daytona dashboard")
    update(root, stage="Reviewing evidence")
    try:
        update(root, review=review(rows))
    except (OSError, ValueError, RuntimeError, KeyError, IndexError, TypeError) as e:
        update(root, reviewError=type(e).__name__)
    update(
        root,
        stage="Complete"
        if len(rows) == 2 * len(names) and all(r.get("result") for r in rows)
        else "Partial",
        done=True,
        finished=time.time(),
    )


def create(scene="silent", provider="NOSANA", runtime="Local", shopper="All"):
    if not all(isinstance(x, str) for x in (scene, provider, runtime, shopper)):
        raise ValueError()
    if scene not in ("wall", "silent", "long") or runtime not in ("Daytona", "Local"):
        raise ValueError()
    if (
        provider not in cloud.BASES
        or cloud.missing(provider)
        or (provider == "QWEN" and not cloud.qwen_enabled())
    ):
        raise ValueError()
    if runtime == "Daytona" and cloud.missing("DAYTONA"):
        raise ValueError()
    names = list(PEOPLE) if shopper == "All" else [shopper]
    if any(name not in PEOPLE for name in names):
        raise ValueError()
    root = RUNS / uuid.uuid4().hex[:12]
    root.mkdir()
    update(
        root,
        id=root.name,
        scene=scene,
        provider=provider,
        model=setting(provider + "_MODEL"),
        runtime=runtime,
        names=names,
        people=PEOPLE,
        started=time.time(),
        stage="Queued",
        done=False,
    )
    return root, (root, scene, provider, runtime, names)


if __name__ == "__main__":
    root, args = create(*sys.argv[1:])
    print(root.name, flush=True)
    execute(*args)
    print(json.loads((root / "state.json").read_text())["stage"])
