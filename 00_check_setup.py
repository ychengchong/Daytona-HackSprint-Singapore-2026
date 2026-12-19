"""Offline setup check. Never prints credentials or sends API calls."""
import os
import shutil
import sys
from importlib.metadata import version

from playwright.sync_api import sync_playwright
from common import ENV, REQUIRED, ROOT, missing, qwen_enabled

print("TrialRun practice | Python", sys.version.split()[0])
print("Virtual environment:", sys.prefix != sys.base_prefix)
print("Local .env:", ENV.is_file())
for package in ("daytona", "playwright", "python-dotenv"):
    print(package, version(package))
files = ("shop.py", "products.json", "index.html", "verify.py", "test_store.py", "smoke.py")
absent = [name for name in files if not (ROOT / name).is_file()]
if absent:
    sys.exit("Missing files: " + ", ".join(absent))
for provider in REQUIRED:
    if provider == "QWEN" and not qwen_enabled():
        print("QWEN disabled (unverified)")
        continue
    fields = missing(provider)
    print(provider, "missing " + ", ".join(fields) if fields else "configured (untested)")
if (ROOT / ".venv/node/node.exe").is_file() and (ROOT / ".venv/alook/node_modules/.bin/alook-app.cmd").is_file():
    print("Alook local CLI installed. Sign-in not checked.")
else:
    print("Alook:", "Node found" if shutil.which("node") else "Node missing", "- see 04_alook.md")
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        print("Local Chromium launched", browser.version)
        browser.close()
except Exception as exc:
    sys.exit(f"Chromium failed ({type(exc).__name__}). Run python -m playwright install chromium --only-shell")
