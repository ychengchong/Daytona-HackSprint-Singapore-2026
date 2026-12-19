"""Scripted fixture tests. These are not AI agents."""

import json
import os
import tempfile
import threading

from playwright.sync_api import sync_playwright

if __package__:
    from stores.form import shop
    from trialrun.verification.verify import verdict
else:
    import shop
    from verify import verdict


def main():
    shop.OUTPUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
        shop.DB = d + "/test.sqlite"
        http = shop.serve()
        threading.Thread(target=http.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:" + str(http.server_port)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        reports = []
        try:
            cases = [
                ("wall", False, False),
                ("wall", True, False),
                ("guest", False, False),
                ("silent", False, False),
                ("guest", False, True),
                ("guest", True, False),
                ("silent", True, False),
                ("guest", False, False),
            ]
            for i, (mode, reg, extra) in enumerate(cases):
                switch = i == len(cases) - 1
                sku, total = (1, 47) if switch else (0, 53)
                p = browser.new_page(viewport={"width": 1280, "height": 820})
                p.set_default_timeout(5000)
                p.goto(base + "/?mode=" + mode + ("&flow=long" if extra else ""))
                p.locator("article").first.wait_for()
                assert p.locator("article").count() == 6
                if not reports:
                    p.screenshot(path=shop.OUTPUT / "latest.png")
                    assert p.request.get(base + "/latest.png").ok
                run = p.evaluate("run")
                assert verdict(shop.evidence(run)) == "NO ORDER"
                p.get_by_role("searchbox").fill("Arc")
                assert p.locator("article").count() == 1

                def click(name, page=p):
                    page.get_by_role("button", name=name, exact=True).click()

                click("Add Arc 01 to bag")
                click("Checkout")
                assert "S$53" in p.locator("main").inner_text()
                if switch:
                    click("Back to shop")
                    click("Add Drift 02 to bag")
                    click("Checkout")
                    assert "S$47" in p.locator("main").inner_text()
                blocked = mode == "wall" and not reg
                if blocked:
                    assert not p.get_by_text("Continue as guest").count()
                    assert shop.evidence(run)["order"] is None
                    p.screenshot(path=shop.OUTPUT / "blocked.png")
                else:
                    click("Register & continue" if reg else "Continue as guest")
                    if extra:
                        click("Confirm standard delivery")
                        assert verdict(shop.evidence(run)) == "NO ORDER"
                        click("Skip gift wrapping")
                        click("Skip accessories")
                    click(f"Pay S${total} (demo)")
                    p.get_by_text("Order confirmed").wait_for()
                    receipt = p.locator("main").inner_text()
                    assert ("Registered checkout" if reg else "Guest checkout") in receipt
                    if not reg and not extra and not switch:
                        p.screenshot(path=shop.OUTPUT / (mode + ".png"))
                    saved = shop.evidence(run)
                    assert saved["signup"] == reg
                    order = saved["order"]
                    assert order[0] in receipt and f"S${total}" in receipt
                    assert order[1:3] == (sku, total)
                    assert bool(order[3]) == (reg or mode == "silent")
                    repeat = p.request.post(
                        base + "/order", data={"run": run, "mode": mode, "signup": reg, "sku": sku}
                    )
                    assert repeat.json()["receipt"] == order[0]
                ev = shop.evidence(run)
                assert ev["accounts_created"] == int(reg or mode == "silent")
                result = verdict(ev)
                assert result == (
                    "NO ORDER"
                    if blocked
                    else "REGISTERED"
                    if reg
                    else "VIOLATED"
                    if mode == "silent"
                    else "KEPT"
                )
                row = ev["order"]
                reports.append(
                    {
                        "run": run,
                        "mode": mode,
                        "registered": reg,
                        "long_flow": extra,
                        "receipt": row[0] if row else None,
                        "sku": row[1] if row else None,
                        "total": row[2] if row else None,
                        "created": ev["accounts_created"],
                        "verdict": result,
                    }
                )
                p.close()
        finally:
            browser.close()
            http.shutdown()
            http.server_close()
        (shop.OUTPUT / "report.json").write_text(json.dumps(reports, indent=2))
        print(
            f"PASS: {len(reports)} scripted checkout cases, including the intentional silent signup. Report in {shop.OUTPUT}."
        )


if __name__ == "__main__":
    main()
