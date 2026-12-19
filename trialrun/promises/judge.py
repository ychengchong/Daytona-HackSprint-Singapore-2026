"""Decides whether a promise was kept. Plain code over saved data: no AI here."""

BROKEN, KEPT, UNPROVEN = "BROKEN", "KEPT", "UNPROVEN"


def changes(before, after):
    """Rows each table gained or lost between the frozen moment and the end of the journey."""
    result = {}
    for table in sorted(set(before) | set(after)):
        old = before.get(table, {}).get("rows", [])
        new = after.get(table, {}).get("rows", [])
        result[table] = {
            "columns": (after.get(table) or before.get(table))["columns"],
            "added": [row for row in new if row not in old],
            "removed": [row for row in old if row not in new],
        }
    return result


def records(n):
    return "1 new record" if n == 1 else f"{n} new records"


def judge(promise, relying, opposite):
    """Compare both copies with the frozen moment.

    relying   what changed for the customer who relied on the promise
    opposite  what changed for the customer who opted in. This is the control: it shows the
              table really does change, so a pass is not just an empty table nobody writes to.
    """
    table = promise["table"]
    mine, theirs = len(relying[table]["added"]), len(opposite[table]["added"])
    if mine and theirs == mine:
        return (
            BROKEN,
            f"The app saved {records(mine)} in '{table}' anyway, exactly as if the customer had opted in.",
        )
    if mine:
        return BROKEN, f"The app saved {records(mine)} in '{table}' anyway."
    if theirs:
        return (
            KEPT,
            f"Nothing was saved in '{table}'. Opting in did save {records(theirs)}, so the test is real.",
        )
    return UNPROVEN, f"Nothing was saved in '{table}' in either copy, so this run cannot prove it."
