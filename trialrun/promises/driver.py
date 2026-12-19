"""Runs INSIDE the Daytona sandbox, next to the app being checked.

  open  start the app and a real browser, walk to the screen where the customer chooses
  act   make one choice in the browser that is ALREADY open, then finish the journey
  dump  print every row the app has saved

The browser and the app keep running after `open` exits. That is what lets TrialRun
fork the live sandbox and make a different choice in each copy.
"""

import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import urllib.request
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
CDP_PORT = 9222
SHOT = HERE / "shot.png"
VIEW = {"width": 640, "height": 660}

# Describe the screen: what it says, where each line sits, and what can be pressed.
DESCRIBE = r"""() => {
  const seen = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' };
  const clean = t => (t || '').replace(/\s+/g, ' ').trim();
  const lines = [], walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, text = clean(node.textContent);
    if (!text || ['SCRIPT', 'STYLE'].includes(node.parentElement.tagName) || !seen(node.parentElement)) continue;
    const range = document.createRange(); range.selectNodeContents(node);
    const r = range.getBoundingClientRect();
    lines.push({text, x: r.x, y: r.y, w: r.width, h: r.height});
  }
  const controls = [...document.querySelectorAll('button, input[type=checkbox], input[type=radio]')]
    .filter(e => seen(e) && !e.disabled).map(e => ({
      kind: e.tagName === 'BUTTON' ? 'button' : e.type,
      label: clean(e.getAttribute('aria-label') || (e.labels && e.labels[0] && e.labels[0].textContent) || e.textContent)
    })).filter(c => c.label);
  return {lines, controls, text: clean(document.body.innerText), width: innerWidth, height: innerHeight};
}"""


def wait_for(url, seconds=25):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            return urllib.request.urlopen(url, timeout=2).read()
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("Nothing answered at " + url)


def start(command, log, **env):
    """Start a process that outlives this script."""
    with open(HERE / log, "wb") as out:
        subprocess.Popen(
            command,
            cwd=HERE,
            stdout=out,
            stderr=out,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
            env={**os.environ, **env},
        )


def browser_binary():
    cache = Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / ".cache/ms-playwright")
    for name in ("chrome-headless-shell", "headless_shell", "chrome"):
        for found in sorted(cache.glob(f"chromium*/*/{name}")):
            return str(found)
    raise RuntimeError("Chromium is not installed in this sandbox")


def connect(playwright):
    browser = playwright.chromium.connect_over_cdp(f"http://127.0.0.1:{CDP_PORT}")
    context = browser.contexts[0]
    page = context.pages[0] if context.pages else context.new_page()
    page.set_default_timeout(8000)
    return page


def press(page, label, exact=True):
    """Tick a checkbox or radio, or press a button, by the words the customer sees."""
    for role in ("checkbox", "radio"):
        box = page.get_by_role(role, name=label, exact=exact)
        if box.count():
            return box.first.check()
    name = label if exact else re.compile("^" + re.escape(label))
    page.get_by_role("button", name=name, exact=exact).first.click()


def open_app(journey):
    from playwright.sync_api import sync_playwright

    start([sys.executable, journey["serve"]], "app.log", SHOP_DB=str(HERE / "app.sqlite"))
    start(
        [
            browser_binary(),
            "--headless",
            "--hide-scrollbars",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            f"--remote-debugging-port={CDP_PORT}",
            f"--user-data-dir={HERE / 'profile'}",
            "about:blank",
        ],
        "browser.log",
    )
    wait_for(journey["url"])
    wait_for(f"http://127.0.0.1:{CDP_PORT}/json/version")
    with sync_playwright() as playwright:
        page = connect(playwright)
        page.set_viewport_size(VIEW)
        page.goto(journey["url"] + journey["start"])
        for label in journey["to_choice"]:
            press(page, label)
        page.screenshot(path=SHOT)
        return page.evaluate(DESCRIBE)


def act(journey, choice):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        page = connect(playwright)
        page.set_viewport_size(VIEW)
        for label in choice:
            press(page, label)
        for label in journey["to_finish"]:
            press(page, label, exact=False)
        page.get_by_text(journey["finished"]).first.wait_for()
        page.screenshot(path=SHOT)
        return page.evaluate(DESCRIBE)


def dump():
    with closing(sqlite3.connect((HERE / "app.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
        names = [
            r[0]
            for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        tables = {}
        for name in names:
            rows = db.execute(f'SELECT * FROM "{name}"')
            tables[name] = {
                "columns": [c[0] for c in rows.description],
                "rows": [list(r) for r in rows],
            }
        return tables


def main():
    command, args = sys.argv[1], [json.loads(a) for a in sys.argv[2:]]
    began = time.time()
    result = (
        {"screen": open_app(*args)}
        if command == "open"
        else {"screen": act(*args)}
        if command == "act"
        else {}
    )
    result["saved"] = dump()
    result["seconds"] = round(time.time() - began, 2)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
