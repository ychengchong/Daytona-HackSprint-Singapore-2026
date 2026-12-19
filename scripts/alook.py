"""Prepare a private summary for manual review without sending anything."""

import argparse
import json
import re

from trialrun.common import ROOT

parser = argparse.ArgumentParser(description=__doc__)
source = parser.add_mutually_exclusive_group()
source.add_argument("--daytona", action="store_true", help="Read scripted sandbox results")
source.add_argument("--run", help="Read a completed autonomous comparison by ID")
args = parser.parse_args()
lines = ["# TrialRun review", ""]
if args.run:
    if not re.fullmatch(r"[a-f0-9]{12}", args.run):
        parser.error("Use the dashboard's 12-character run ID.")
    path = ROOT / "runs" / args.run / "state.json"
    if not path.is_file():
        parser.error("Run unavailable.")
    state = json.loads(path.read_text())
    if not state["done"]:
        parser.error("Wait for both phases to finish.")
    lines += [
        f"AI decisions via {state['provider']} on {state['runtime']} Chromium",
        "",
        "| Shopper | Phase | Checkout | Actions | Orders | Accounts | SGD | Verdict |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name in state["names"]:
        for phase in ("before", "after"):
            row = state.get(phase + "-" + name, {})
            result = row.get("result", {})
            data = [
                name,
                phase,
                row.get("scene", "-"),
                len(row.get("history", [])),
                result.get("orders", "-"),
                result.get("accounts", "-"),
                result.get("total", "-"),
                row.get("status", "Incomplete"),
            ]
            lines.append("| " + " | ".join(map(str, data)) + " |")
else:
    folder = ROOT / "daytona-results" if args.daytona else ROOT / "runs/smoke"
    report = folder / "report.json"
    if not report.is_file():
        parser.error(
            "Run python -m scripts.daytona_browser first."
            if args.daytona
            else "Run python -m tests.smoke first."
        )
    rows = json.loads(report.read_text(encoding="utf-8"))
    lines += [
        "Scripted checkouts from " + ("Daytona" if args.daytona else "local Chromium"),
        "",
        "| Mode | Signup | Long flow | Total SGD | New accounts | Verdict |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        total = row["total"] if row["total"] is not None else "-"
        lines.append(
            f"| {row['mode']} | {row['registered']} | {row['long_flow']} | "
            f"{total} | {row['created']} | {row['verdict']} |"
        )
lines += [
    "",
    "Which customer promise should we retest? Suggest one regression check using the order and account evidence.",
]
note = ROOT / "exports" / "alook-review.md"
note.parent.mkdir(exist_ok=True)
note.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("Prepared exports/alook-review.md locally. Review it before sharing. Nothing was sent.")
