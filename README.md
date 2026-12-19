# TrialRun | AI checkout verification

Does a guest receipt prove that no account was created? TrialRun puts three AI shoppers through two versions of a synthetic store and checks the actual SQLite records. Each shopper sees the page, picks one allowed control, and gets a fresh observation after every click.

## Combined hackathon demo

Open **TrialRun-TEAM.html** for the recorded checkout journeys and promise verification tabs. Both work offline. The root checkout dashboard and the [promise checker](practice/TrialRun/README.md) use the same shop, catalogue and order validation. The promise journey enables the optional newsletter checkbox. Loop Bikes remains a separate fixture.

The original [team implementation](https://github.com/MarshyKid/best-daytona-team) and the personal practice history are preserved. The shop, verification scripts and provider checks started as pre-event practice. See the [team credits](practice/TrialRun/README.md) for the split.

For both applications, follow the platform setup below and install the combined dependencies from the root in the activated environment. These checks use local fixtures and mocked providers.

    python -m pip install -r practice/TrialRun/requirements.txt
    python test_store.py
    python test_trialrun.py
    python practice/TrialRun/test_trialrun.py
    python smoke.py
    python build_team_demo.py

The builder uses the bundled recordings unless a newer checkout export exists in the ignored exports directory. Open exports/TrialRun-TEAM.html to check the rebuilt demo. Keep recordings private until reviewed.

## Present in 30 seconds

1. Open **TrialRun-demo.html** on the prepared Windows laptop. This is a self-contained recorded replay, so it works without Wi-Fi, keys or Python. The bundled recording is tracked. New local exports stay under exports/. See [DEMO.md](DEMO.md) for the pitch.
2. Show the two guest receipts. Ask which customer account was created. Press **Reveal SQLite evidence**, then **Explore all journeys**.
3. Click **Replay** or any step under a browser. Compare **Before** and **After**. Open a screenshot to inspect the original. Choose the registration or long checkout recording in the dropdown.

## Run a new experiment

Open the team repository root. On the prepared laptop double-click **Start-TrialRun.bat**, or run one of the following commands after setup.

Windows PowerShell

    .\.venv\Scripts\python.exe dashboard.py

macOS / Linux

    ./.venv/bin/python dashboard.py

Open [Checkout lab](http://127.0.0.1:8787/). Select the checkout problem, customer, browser location and decision provider. **Run comparison** uses real provider credits. Every comparison runs both the selected variant and the standard guest flow. Use one customer with Local for a short test. Daytona needs additional startup time and downloads Chromium. Allow several minutes for all three shoppers. Leave the controller running until cleanup finishes. If interrupted, check the Daytona dashboard.

The dashboard runs only on loopback. Keep it private. Use **Save replay** for a standalone HTML file that contains the selected screenshots, run metadata, model summaries and measured outcomes. Review it before sharing. To build a multi-experiment file, supply completed run IDs from the dashboard, in display order. This replaces exports/TrialRun-demo.html and leaves the bundled recording intact.

    python dashboard.py export RUN_ID SECOND_RUN_ID

A generated HTML file can be opened directly or hosted as a static page after team approval. It contains no live API controls. Do not serve the project folder, .env or raw runs directory.

## What is measured

| Shopper | Budget | Actions | Constraint |
|---|---:|---:|---|
| Alex | S$100 | 5 | Finish quickly |
| Sarah | S$50 | 12 | Stay within budget, including delivery |
| James | S$100 | 12 | Never register |

All prefer Arc 01 and can substitute a cheaper pair. The simulated S$8 fee changes the Arc total to S$53. Drift totals S$47. The before variants test silent signup, required registration or three extra screens. The after run switches to the prepared normal guest checkout. No code is rewritten by the model.

- **engine.py** runs up to three workers concurrently per phase. Nosana makes live decisions by default. Optional Qwen Cloud is disabled and unverified. A separate Nosana call reviews the final action summaries. It may use the same model as the shoppers. Its commentary can be wrong and cannot change the verdict.
- **worker.py** starts a separate store, browser and database per session locally or inside one disposable Daytona sandbox. Only the fixed worker and store assets go to Daytona. The model receives the goal, constraints, visible text, allowed controls and prior actions. It cannot supply executable code or arbitrary destinations.
- The worker enforces budgets, signup restrictions, repeated-action limits and timeouts. It checks the receipt, run ID, item, price, account link and actual account rows. A paid order can still be a privacy violation. A blocked flow, action limit, user stop and infrastructure failure are distinct outcomes. Missing evidence is not counted as success.
- **dashboard.py** retains local records in the ignored runs folder. Local databases stay there. Remote databases are checked in the sandbox before deletion. The recorded screenshots and measured results are downloaded. Keep only runs you need.
- **04_alook.py --run RUN_ID** generates a local, redacted review note for a manual team handoff. See [Alook setup](04_alook.md). No automatic messaging.
- Run **python -m unittest -v test_trialrun**, **python test_store.py** and **python smoke.py** from the activated environment for offline regression checks. The numbered checks below remain separate from autonomous experiments.

These are diagnostic examples on one controlled site, not conversion estimates. Keep this practice branch separate from the final entry until the organisers confirm [reuse rules](https://luma.com/daytonasgdec). Disclose reused code.


## Team workflow

Run the numbered scripts from the repository root. The numbered scripts adapt the [HackSprint SG starter](https://github.com/TeckTinkerere/hacksprint-sg-starter) for pre-event practice. Each teammate needs their own environment. Follow the platform setup below first.

| Step | Script | Purpose |
|---|---|---|
| 00 | 00_check_setup.py | Check package versions, settings and Chromium locally |
| 01 | 01_qwen_hello.py | Send a short Qwen Cloud probe or an optional quoted question |
| 02 | 02_daytona_run_code.py | Run scripted Chromium checkouts in a disposable Daytona v2 sandbox |
| 03 | 03_nosana_chat.py | Send a short Nosana probe or an optional quoted question |
| 04 | 04_alook.py | Build a local review note from report.json. See [Alook setup](04_alook.md) |
| 05 | 05_combo_code_runner.py | Run 00, backend tests, browser tests and 04 locally |

Run all local checks from PowerShell with the first command or macOS Terminal with the second.

    .\.venv\Scripts\python.exe 05_combo_code_runner.py

    ./.venv/bin/python 05_combo_code_runner.py

Steps 01, 02 and 03 use sponsor credits. Adding --live to step 05 runs those checks after the local tests. It excludes disabled Qwen and exits unsuccessfully if an enabled provider fails or lacks settings. Alook review requires a separate manual handoff. Only the fixed worker and fixture run in Daytona.

### Qwen Cloud scaffold (unverified)

Qwen is off by default, including in existing environments without a QWEN_ENABLED setting.
Steps 05 with --live and cloud.py models can check the other providers independently.
Running step 01 while disabled reports that no request was sent and exits with code 1.

The backend entry point cloud.qwen_chat(prompt) returns the model reply as text.
It raises an error when disabled or missing credentials. It never invents an answer.
The regression checks remain scripted. Live comparisons use Nosana unless Qwen Cloud is explicitly enabled and selected.

When access is available, set QWEN_API_KEY and QWEN_MODEL in your private .env,
confirm QWEN_BASE_URL for your region, then set QWEN_ENABLED=true.
Only then run step 01 for a live, credit-billed check. Never commit the private .env.

## Workshop resources

| Sponsor | Claim |
|---|---|
| Daytona | https://qr.mohdaslam.dev/r/hs-daytona |
| Nosana | https://qr.mohdaslam.dev/r/hs-nosana |
| Qwen Cloud | https://qr.mohdaslam.dev/r/hs-qwen |
| Alook | alook.ai, code on the Alook credits slide |

## Run the shop on macOS or Windows

Open the folder containing `shop.py` in VS Code and choose **Terminal > New Terminal**. Follow the steps for your operating system. Create a fresh `.venv` on each computer.

### macOS (Terminal or zsh)

**Quick start** ? If Python 3 is installed, run `python3 shop.py` and open [guest checkout](http://127.0.0.1:8765/?mode=guest). The shop alone needs no extra packages. Press **Control+C** before starting another instance.

For the full kit, check `python3.12 --version`. If the command is missing, install Python 3.12 using the [Python macOS installer](https://www.python.org/downloads/macos/) and reopen Terminal. If you already use Homebrew, you can run `brew install python@3.12` instead.

Run these setup commands once per Mac.

    python3.12 -m venv .venv
    ./.venv/bin/python -m pip install -r requirements.txt
    ./.venv/bin/python -m pip check
    ./.venv/bin/python -m playwright install chromium --only-shell

Start the shop with this command each time.

    ./.venv/bin/python shop.py

In VS Code, press **Cmd+Shift+P**, select **Python: Select Interpreter**, and choose `.venv/bin/python`. The commands use the environment directly, so activation is optional.

### Windows (PowerShell)

Open PowerShell in this folder. The shop uses only the standard library. For the full practice kit use Python 3.12. The pinned packages require Python 3.10 or newer. If .venv already exists and dependencies are installed, skip setup.

    & "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m pip check
    .\.venv\Scripts\python.exe -m playwright install chromium --only-shell

In VS Code use Python > Select Interpreter and choose .venv. No activation or system PATH changes are needed. Start one shop instance.

    .\.venv\Scripts\python.exe shop.py

### Try the checkout scenarios

Open [the practice shop](http://127.0.0.1:8765/). Keep this terminal open. Ctrl+C stops it. On Windows you can also double-click Start-Windows.bat and refresh if the browser opens first. Use a second terminal in this folder for the other commands.

| Try this | Expected behaviour |
|---|---|
| [Registration wall](http://127.0.0.1:8765/?mode=wall) | A shopper who refuses registration cannot finish. Registration creates a synthetic account without personal details. |
| [Guest](http://127.0.0.1:8765/?mode=guest) | Choose Continue as guest. A completed order creates no account. |
| [Silent signup](http://127.0.0.1:8765/?mode=silent) | Choose Continue as guest. The receipt says guest but the mock store creates an account. |
| [Long path](http://127.0.0.1:8765/?mode=guest&flow=long) | Three extra screens push the purchase past a five-action budget. |

Try Arc 01 at S$45. Checkout adds S$8 delivery, exceeding a S$50 total budget. Drift 02 fits at S$47. The bag holds one product at a time. A new selection replaces the old one.

After each payment, run the following in the second terminal to inspect the latest receipt and account count. Check the receipt ID matches the one on screen. A blocked attempt has no new receipt.

**macOS**

    ./.venv/bin/python verify.py

**Windows**

    .\.venv\Scripts\python.exe verify.py

For a specific attempt, open the browser developer console on the shop tab and enter `run` before reloading. Replace `YOUR_RUN_ID` below with the UUID without quotes. Use it even for blocked attempts, since the default command shows the latest completed purchase.

**macOS**

    ./.venv/bin/python verify.py YOUR_RUN_ID

**Windows**

    .\.venv\Scripts\python.exe verify.py YOUR_RUN_ID

Compare a guest purchase with silent signup. Both receipts say guest. The verifier checks the submitted registration choice, order account link and actual SQLite account count for the run. A guest with either an account link or a new account fails. Older orders without a saved choice return UNKNOWN. NO ORDER can also mean an unknown ID. Confirm the wall in the browser.

## Local regression checks

**macOS**

    ./.venv/bin/python test_store.py
    ./.venv/bin/python smoke.py

**Windows**

    .\.venv\Scripts\python.exe test_store.py
    .\.venv\Scripts\python.exe smoke.py

The first command checks order validation, duplicate requests and independent account evidence. The second runs eight scripted Chromium journeys with separate browser contexts and run IDs in a temporary database. It checks the registration wall, explicit signup, both guest outcomes, the long flow and switching to Drift. It continues beyond action five to test the entire long checkout. No AI decisions are involved.

Inspect latest.png, blocked.png, guest.png, silent.png and report.json. With shop.py running, [view the catalogue screenshot](http://127.0.0.1:8765/latest.png). The temporary database is discarded after testing. Use verify.py for the persistent practice shop only.

### Live provider checks

Live requests may use sponsor credits. Copy the template once, then fill in the private .env file locally with the workshop keys and model IDs. Never share or commit it. The numbered scripts read the root settings through common.py. Existing environment variables take precedence.

**macOS**

    cp -n .env.example .env

**Windows**

    if (!(Test-Path .env)) { Copy-Item .env.example .env }

Run the appropriate check from this folder.

**macOS**

    ./.venv/bin/python cloud.py models
    ./.venv/bin/python cloud.py browser

**Windows**

    .\.venv\Scripts\python.exe cloud.py models
    .\.venv\Scripts\python.exe cloud.py browser

The first command checks Nosana inference and, when enabled, Qwen Cloud for non-empty chat replies. The second creates one Daytona v2 sandbox, sends only the fixture files, installs Chromium and Playwright, runs the scripted tests, downloads artifacts to daytona-results and requests deletion in a finally block. Check the dashboard after any interruption. The tested sandbox setup uses Python 3.10+, venv, apt, outbound package access and root or passwordless sudo to install libatomic1 if missing and Chromium dependencies. If installation fails, ask for the workshop browser image. The sandbox receives only the shop, catalogue, HTML, smoke tests and verifier. Local artifacts stay separate.

### Verification and scope

Chromium and SQLite checks passed on Windows during practice. The macOS instructions have not yet been tested on a Mac. A live Daytona sandbox passed all eight scripted journeys. Four screenshots and report.json were downloaded and sandbox deletion was confirmed. Nosana returned a response in the original practice checkout. Qwen Cloud and Alook review remain unverified. Confirm sponsor requirements and practice code eligibility with the organisers. The autonomous dashboard uses synthetic payments and runs locally. No public deployment is included.

### References

[Daytona quickstart](https://www.daytona.com/docs/quickstart) · [Qwen Singapore](https://docs.qwencloud.com/developer-guides/getting-started/singapore-regional-access-information) · [Nosana inference](https://learn.nosana.com/llm/)

[Inspector](https://github.com/wlu03/Inspector) inspired browser interaction. [A/B GPT](https://github.com/RogutKuba/daytona-hackathon) inspired paired runs. The practice fixture focuses on checking the customer promise against stored account changes.
