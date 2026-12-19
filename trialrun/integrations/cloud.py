"""Run from this directory. Uses real provider credits only when invoked."""

import json
import sys
import urllib.request
from importlib.metadata import version

from trialrun.common import BASES, ROOT, missing, qwen_enabled, setting

# Workers run as standalone scripts inside a flat sandbox directory.
FORM = ROOT / "stores/form"
UPLOADS = {
    "shop.py": FORM / "shop.py",
    "index.html": FORM / "index.html",
    "products.json": FORM / "products.json",
    "worker.py": ROOT / "trialrun/journey/worker.py",
    "verify.py": ROOT / "trialrun/verification/verify.py",
    "smoke.py": ROOT / "tests/smoke.py",
}
JOURNEY_FILES = ("shop.py", "index.html", "products.json", "worker.py")
SMOKE_FILES = (*JOURNEY_FILES[:3], "verify.py", "smoke.py")


def prepare(box, files):
    for name in files:
        box.fs.write_bytes("/tmp/" + name, UPLOADS[name].read_bytes())
    for cmd in [
        "cd /tmp && python3 -m venv env && env/bin/pip install -q playwright=="
        + version("playwright"),
        # Playwright's bundled Node needs libatomic before it can install Chromium.
        (
            "if ! python3 -c \"import ctypes; ctypes.CDLL('libatomic.so.1')\" 2>/dev/null; then "
            'if [ "$(id -u)" = 0 ]; then apt-get update -qq && apt-get install -y libatomic1; '
            "else sudo -n apt-get update -qq && sudo -n apt-get install -y libatomic1; fi; fi"
        ),
        "cd /tmp && env/bin/python -m playwright install --with-deps chromium --only-shell",
    ]:
        print(cmd, flush=True)
        res = box.process.run(cmd, execution_timeout=150, timeout=165)
        if res.exit_code != 0:
            print("Sandbox process failed", res.reason, res.exit_code)
            raise RuntimeError("Sandbox process failed")


def browser():
    from daytona import Daytona, DaytonaConfig

    client = Daytona(DaytonaConfig(api_key=setting("DAYTONA_API_KEY")))
    box = client.v2.create()
    try:
        print("Daytona sandbox", box.id, flush=True)
        prepare(box, SMOKE_FILES)
        res = box.process.run(
            "cd /tmp && env/bin/python smoke.py", execution_timeout=150, timeout=165
        )
        if res.exit_code != 0:
            raise RuntimeError("Browser checks failed")
        (ROOT / "daytona-results").mkdir(exist_ok=True)
        for name in ["latest.png", "blocked.png", "guest.png", "silent.png", "report.json"]:
            data = box.fs.read_bytes("/tmp/" + name)
            if name.endswith(".png") and not data.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Invalid screenshot")
            if name == "report.json" and not json.loads(data):
                raise ValueError("Empty report")
            ((ROOT / "daytona-results") / name).write_bytes(data)
        print("PASS: downloaded screenshots and results")
    finally:
        box.delete()
        print("Deleted sandbox")


def chat(provider: str, prompt: str) -> str:
    """Return model text to the caller. No browser actions or fallback responses."""
    if provider not in BASES:
        raise ValueError("Unknown chat provider")
    if provider == "QWEN" and not qwen_enabled():
        raise RuntimeError("Qwen Cloud is disabled")
    if missing(provider):
        raise ValueError("Missing model or API key")
    if not prompt.strip():
        raise ValueError("A non-empty message is required")
    base = setting(provider + "_BASE_URL", BASES[provider])
    key = setting(provider + "_API_KEY")
    model = setting(provider + "_MODEL")
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
    }
    request = urllib.request.Request(
        base.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        message = json.load(response)["choices"][0]["message"]["content"]
    if not isinstance(message, str) or not message.strip():
        raise ValueError("Empty model response")
    return message.strip()


def qwen_chat(prompt: str) -> str:
    """Backend entry point for a future TrialRun caller."""
    return chat("QWEN", prompt)


def active_providers(providers):
    for provider in providers:
        if provider == "QWEN" and not qwen_enabled():
            print("QWEN disabled. No request sent. Live access unverified.")
            continue
        yield provider


def check_provider(provider, prompt=None):
    if provider == "QWEN" and not qwen_enabled():
        print("QWEN disabled. No request sent. Live access unverified.")
        return 1
    absent = missing(provider)
    if absent:
        print(f"{provider} skipped. Set {', '.join(absent)} in .env.")
        return 1
    try:
        if provider == "DAYTONA":
            browser()
        else:
            question = prompt or "Reply with the single word ready."
            message = qwen_chat(question) if provider == "QWEN" else chat(provider, question)
            print(provider, "PASS: received text")
            if prompt:
                print(message)
    except Exception as exc:  # noqa: BLE001 - keep provider details out of CLI output
        status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        print(provider, "failed", type(exc).__name__, status or "")
        if provider == "DAYTONA":
            print("Check the Daytona dashboard for a remaining sandbox.")
        return 1
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["browser"]:
        sys.exit(check_provider("DAYTONA"))
    if sys.argv[1:] == ["models"]:
        results = [check_provider(provider) for provider in active_providers(("QWEN", "NOSANA"))]
        sys.exit(max(results))
    sys.exit("Use python -m trialrun.integrations.cloud browser or models")
