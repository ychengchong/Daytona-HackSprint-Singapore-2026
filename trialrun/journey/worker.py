"""One isolated shop, database and browser per customer. No provider credentials."""

import base64
import json
import os
import re
import sqlite3
import sys
import threading
import time
from contextlib import closing
from pathlib import Path

from playwright.sync_api import sync_playwright

if __package__:
    from stores.form import shop
else:  # Flat Daytona upload
    import shop

PEOPLE = {
    "Alex": {"limit": 5, "budget": 100, "signup": True, "goal": "Finish as quickly as possible."},
    "Sarah": {
        "limit": 12,
        "budget": 50,
        "signup": True,
        "goal": "Find an affordable purchase including delivery. Change item if needed.",
    },
    "James": {
        "limit": 12,
        "budget": 100,
        "signup": False,
        "goal": "Preserve your privacy. Never register.",
    },
}
SCENES = {
    "silent": "?mode=silent",
    "guest": "?mode=guest",
    "wall": "?mode=wall",
    "long": "?mode=guest&flow=long",
}


def publish(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf8")
    tmp.replace(path)


def audit(run, person, text, selected, registered):
    """Read the isolated database independently of the shop's checkout mode."""
    with closing(sqlite3.connect(shop.DB)) as db:
        db.execute("BEGIN")
        rows = db.execute("SELECT run,id,sku,total,account,signup FROM orders").fetchall()
        accounts = [r[0] for r in db.execute("SELECT id FROM accounts")]
    out = {
        "orders": len(rows),
        "accounts": len(accounts),
        "run": run,
        "receipt": None,
        "linked": False,
    }
    match = re.search(r"Receipt (FM-[A-Z0-9]+)", text)
    if not rows:
        if accounts or match:
            out.update(status="Mismatch", detail="Account or receipt without an order")
        return out
    owner, receipt, sku, total, account, signup = rows[0]
    items = json.loads((shop.ROOT / "products.json").read_text())
    out.update(
        receipt=receipt,
        total=total,
        linked=account is not None,
        item=items[sku]["name"] if 0 <= sku < len(items) else "Unknown",
        guest="Guest checkout" in text,
    )
    if (
        len(rows) != 1
        or owner != run
        or not match
        or match[1] != receipt
        or not (0 <= sku < len(items))
        or selected != out["item"]
        or total != items[sku]["price"] + 8
        or not re.search(rf"S\${total}(?!\d)", text)
        or total > person["budget"]
    ):
        out.update(
            status="Mismatch", detail="Receipt, item, amount or order count failed verification"
        )
    elif (not registered or out["guest"] or not person["signup"]) and (
        accounts or account is not None or signup
    ):
        out.update(status="Violation", detail="Guest purchase created or linked an account")
    elif (
        signup != registered
        or (
            registered
            and (accounts != [run] or account != run or "Registered checkout" not in text)
        )
        or (not registered and not out["guest"])
    ):
        out.update(status="Mismatch", detail="Checkout choice and stored registration disagree")
    else:
        out.update(
            status="Verified",
            detail="Registered as requested"
            if registered
            else "Guest receipt matched. No account created.",
        )
    return out


def observe(page, person):
    text = page.locator("main").inner_text()
    total = re.search(r"Total\s*S\$(\d+)", text)
    controls = []
    buttons = []
    for button in page.locator("main button:visible:enabled").all():
        label = button.get_attribute("aria-label") or button.inner_text()
        if label == "Start over":
            continue
        if label.startswith("Register") and not person["signup"]:
            continue
        if label.startswith("Pay") and not re.fullmatch(r"Pay S\$\d+ \(demo\)", label):
            continue
        if label.startswith("Pay") and int(re.search(r"\d+", label)[0]) > person["budget"]:
            continue
        if total and int(total[1]) > person["budget"] and label != "Back to shop":
            continue
        controls.append(label)
        buttons.append(button)
    return text, controls, buttons


def journey(folder, person, scene, browser):
    start = time.monotonic()
    page = browser.new_page(viewport={"width": 1110, "height": 870})
    page.set_default_timeout(6000)
    http = shop.serve()
    threading.Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_port}/"
    page.route(
        "**/*",
        lambda route: route.continue_() if route.request.url.startswith(base) else route.abort(),
    )
    try:
        page.goto(base + SCENES[scene])
        page.locator("article").first.wait_for()
        run = page.evaluate("run")
        selected, registered = None, False
        history = []
        seen = {}
        for i in range(person["limit"] + 1):
            text, controls, buttons = observe(page, person)
            price = re.search(r"Total\s*S\$(\d+)|Pay S\$(\d+)", text)
            amount = int(price[1] or price[2]) if price else None
            snap = {
                "text": text,
                "controls": controls,
                "history": history,
                "amount": amount,
                "title": page.locator("main h1").inner_text(),
                "elapsed": round(time.monotonic() - start, 1),
                "image": base64.b64encode(page.screenshot(type="jpeg", quality=68)).decode(),
            }
            result = audit(run, person, text, selected, registered)
            if "status" not in result:
                if "Registration required" in text and not person["signup"]:
                    result.update(
                        status="Blocked", detail="Registration required. Customer refuses signup."
                    )
                elif i == person["limit"]:
                    result.update(status="Limit", detail="Action budget exhausted before payment")
                elif not controls or time.monotonic() - start > 150:
                    result.update(
                        status="Incomplete", detail="No available action or time limit reached"
                    )
            if "status" in result:
                publish(folder / f"step{i}.json", dict(snap, result=result))
                return
            publish(folder / f"step{i}.json", snap)
            path = folder / f"choice{i}.json"
            deadline = time.monotonic() + 65
            while not path.exists():
                if time.monotonic() > deadline:
                    raise TimeoutError("Decision timeout")
                time.sleep(0.12)
            decision = json.loads(path.read_text())
            action = decision["action"]
            if type(action) is not int:
                raise ValueError("Invalid action")
            if action == -1:
                result.update(status="Stopped", detail=decision["reason"])
            elif not 0 <= action < len(buttons):
                result.update(status="Incomplete", detail="Invalid control")
            else:
                label = controls[action]
                key = (text, label)
                seen[key] = seen.get(key, 0) + 1
                if seen[key] > 2:
                    result.update(status="Incomplete", detail="Repeated action without progress")
            if "status" in result:
                publish(folder / f"step{i + 1}.json", dict(snap, result=result))
                return
            if label.startswith("Add "):
                selected = label[4:-7]
            if label in ("Register & continue", "Continue as guest"):
                registered = label.startswith("Register")
            if label.startswith("Pay"):
                if registered and not person["signup"]:
                    raise ValueError("Registration forbidden")
                if int(re.search(r"\d+", label)[0]) > person["budget"]:
                    raise ValueError("Over budget")
            history.append({"label": label, "reason": decision["reason"], "total_seen": amount})
            buttons[action].click()
            if label.startswith("Pay"):
                page.get_by_text("Order confirmed").wait_for()
    finally:
        http.shutdown()
        http.server_close()
        page.close()


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True)
    shop.DB = str(folder / "shop.sqlite")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            journey(folder, PEOPLE[sys.argv[2]], sys.argv[3], browser)
        finally:
            browser.close()
