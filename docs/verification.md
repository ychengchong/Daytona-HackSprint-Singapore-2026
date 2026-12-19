# Reading the evidence

All payments, customers and account records are synthetic. The HTML recordings include the measured outcomes. The screenshots in the [README](../README.md) were captured from the combined offline replay.

## Customer journeys

Open [the checkout replay](../demos/TrialRun-demo.html), reveal the SQLite evidence and select **Explore all journeys**. Use the saved runs menu to switch experiments. A different customer, browser context and database are used for each independent attempt. The same personas run against the selected variation and then the standard guest flow.

| Run | Runtime | What to inspect |
|---|---|---|
| `a676b7301454` | Daytona | All three shoppers completed both purchases. The silent variant created one account per guest. The reference created none. James paid S$53 in four actions in both versions. |
| `ad0a22d2f73c` | Local Chromium | James encountered mandatory registration after two actions. With the guest option he paid S$53 in four. |
| `8a1f3e77bef0` | Local Chromium | Alex reached his five-action limit without an order. The reference took four actions. |

In the first run Sarah saw S$45 plus S$8 delivery, went back and selected Drift 02 for S$47 delivered. Both attempts took seven actions. The [worker](../trialrun/journey/worker.py) restricts available controls when the total exceeds the budget. The [controller](../trialrun/journey/engine.py) asks for one control index and retries malformed choices once. It supplies visible text, action history, remaining budget in actions and allowed controls. It excludes the scenario label and private database state.

The worker compares the selected product, displayed amount, receipt identifier, signup choice, order link and account rows. A guest receipt with a new account is a violation. A missing order after a registration wall or exhausted action limit is a separate outcome. The optional Nosana summary reads the measured outcomes after execution.

## Application promises

The [reader](../trialrun/promises/reader.py) receives a screenshot, visible text, control labels and table names with their columns. It validates that the quote, controls and table exist. Each distinct choice sequence gets its own copy of the running application. If a checkbox is the difference, both paths finish with the same button.

The [judge](../trialrun/promises/judge.py) compares each copy with the original snapshot. A forbidden insert breaks a promise even when both copies add the same row. If neither path inserts anything, the result is unproven. The opt-in control demonstrates that the table is writable.

| Store | Original | Fixed copy | Control |
|---|---|---|---|
| FORM Audio | [Guest added one account](../demos/samples/20261219-160203-shop/report.json) | [Guest added none](../demos/samples/20261219-160226-shop-fixed/report.json) | Registration added one account in each version. Checking the offers box added one subscriber, leaving it blank added none. |
| Loop Bikes | [Day pass added one membership](../demos/samples/20261219-160114-loop/report.json) | [Day pass added none](../demos/samples/20261219-160136-loop-fixed/report.json) | Joining added a membership in both versions. Partner sharing added a record only when selected. |

Each JSON report records the two promises, choices, added and removed rows, and screenshot filenames. A day-pass membership row represents enrolment in the synthetic S$18 monthly plan. It does not establish that money was collected. Records in these examples cannot demonstrate delivery of email or disclosure of personal data.

## Provenance

The FORM Audio shop, scripted checks, SQLite verifier and provider probes started as pre-event practice. Hackathon work added autonomous shopper comparisons, promise reading, state forks, the Loop Bikes fixture, newsletter consent checks and the combined replay. The original recordings predate the repository reorganisation. Their source hashes identify the original runs and need not match the formatted fixtures.
