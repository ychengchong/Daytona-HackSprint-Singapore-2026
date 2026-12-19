# TrialRun

**Tests check that your code works. TrialRun checks that your app is telling the truth.**

Two shoppers can see the same guest receipt while only one leaves with an unwanted account. TrialRun drives a browser through checkout, then compares the customer's choice with what the application saved in SQLite.

**[Download the interactive demo](demos/TrialRun-TEAM.html)** · [Evidence and methodology](docs/verification.md) · [Developer guide](docs/running.md)

On GitHub, open the demo file and choose **Download raw file**. Open it locally in a browser. Both tabs contain recorded experiments and work without Python, credentials or Wi-Fi.

![Two S$53 guest receipts. The first order created an account and the second created none.](docs/assets/guest-evidence.png)

Select **Reveal SQLite evidence**, then **Explore all journeys** to inspect each shopper's clicks. Switch to **Promise verification** and select **Show recorded fix** to compare database changes for the same decision.

## Two questions a checkout test can miss

**Can the customer finish on their own terms?** A delivery fee can put an item over budget. A registration wall can exclude a guest. An extra screen can exhaust a shopper's patience. In the journey dashboard, a model chooses one allowed control at a time from visible text and prior actions. Playwright executes the choice. Python enforces spending, signup and action limits, then checks the receipt, order and accounts independently.

**Did the application honour the customer's choice?** A successful payment can hide an unwanted subscription. The promise checker follows a scripted route to a decision screen. A vision model identifies a claim, the relevant controls and a database table. Daytona forks the running application and browser from that point. Each copy takes a different path. Python compares the resulting rows against the common starting state.

![FORM Audio promise report showing guest, registration and optional newsletter decisions with their database changes.](docs/assets/promise-check.png)

## Recorded results

These experiments use two synthetic applications with deliberately introduced bugs. The journey comparison uses the standard guest flow as its reference. The promise checker applies a one-line fix to an uploaded copy of each store. The rows below describe individual recordings, not population estimates.

| Experiment | Original behaviour | Reference or fixed behaviour |
|---|---|---|
| FORM Audio guest checkout | Three completed guest orders created three unwanted accounts | Three completed guest orders created zero accounts |
| James and the registration wall | Blocked after two actions, no order | Verified guest order in four actions |
| Alex and checkout friction | Five actions spent before payment | Paid in four actions |
| Sarah and the delivery fee | Arc 01 cost S$53 delivered. She switched to Drift 02 for S$47 | Same switch and price, with no account created |
| Loop Bikes day pass | Declining Loop Plus still created one monthly membership | Declining created none. Joining created one |
| Optional newsletter | Only the checked box created a subscription | The same consent check passed after the account fix |

Inspect the [journey recording](demos/TrialRun-demo.html) and [four promise reports](demos/samples). The [evidence guide](docs/verification.md) maps the findings to run IDs and control choices.

## Customer personas

The [browser worker](trialrun/journey/worker.py) enforces these limits. Each shopper prefers Arc 01 and may substitute a cheaper product. Budgets include delivery.

| Shopper | Goal | Click limit | Budget | Registration |
|---|---|---:|---:|---|
| Alex | Finish quickly | 5 | S$100 | Allowed |
| Sarah | Stay within budget | 12 | S$50 | Allowed |
| James | Protect privacy | 12 | S$100 | Forbidden |

## Architecture

The two workflows run independently. The combined demo presents their saved results side by side.

```mermaid
flowchart TD
  subgraph J["Customer journey testing"]
    A["Scenario and persona"] --> B["Python controller"]
    B --> C["Playwright worker on local machine or Daytona"]
    C -->|"Visible text and allowed controls"| B
    B -->|"Decision request"| D["Nosana or optional Qwen Cloud"]
    D -->|"Control index"| B
    C --> E["Receipt and isolated SQLite database"]
    E --> F["Python order and account audit"]
    F --> G["Journey dashboard"]
  end
  subgraph P["Promise verification"]
    H["Scripted Playwright route in Daytona"] --> I["Decision screen and initial SQLite rows"]
    I -->|"Screenshot, controls and schema"| K["Vision model on Nosana"]
    I --> L["Daytona forks of the same live state"]
    K -->|"Validated choices"| M["Playwright acts in each copy"]
    L --> M
    M --> N["Compare SQLite changes with initial rows"]
    N --> O["Promise report"]
  end
```

The model proposes actions and interprets interface text. The [judge](trialrun/promises/judge.py) assigns **Broken** if relying on the promise adds a forbidden row, **Kept** if only the opt-in control adds one, and **Unproven** if neither path adds one. An optional model summary cannot override the database checks.

## Quick start

For a recorded walkthrough, open [demos/TrialRun-TEAM.html](demos/TrialRun-TEAM.html) locally. For the dashboards and tests, use Python 3.12 from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium --only-shell
python -m scripts.check_all
```

On macOS or Linux, activate with `source .venv/bin/activate` instead. The default test suite runs offline after installation and uses simulated model responses. No keys are required.

| Start from the activated environment | Open locally |
|---|---|
| `python -m trialrun` | [Checkout lab](http://127.0.0.1:8787/) |
| `python -m trialrun.promises --no-open` | [Promise verification](http://127.0.0.1:8900/) |
| `python -m scripts.build_team_demo` | Rebuilds `exports/TrialRun-TEAM.html` from recordings |

Windows users can also double-click [Start-TrialRun.bat](Start-TrialRun.bat) after setup. Use separate terminals for the two dashboards and Ctrl+C to stop each server.

**Live runs can spend credits.** Copy [.env.example](.env.example) to `.env` and fill in only the providers you use. Local browser journeys still call a model. Promise checks require Daytona and a vision-capable Nosana deployment. See [configuration and cleanup](docs/running.md) before starting a new run.

## Technology

| Component | Role |
|---|---|
| Python and SQLite | Local HTTP servers, worker coordination, isolated order data and deterministic checks |
| Playwright and Chromium | Browser controls, screenshots and scripted regression tests |
| Daytona | Optional remote journey workers and live sandbox forks for promise checks |
| Nosana | Inference endpoint for the recorded Qwen model, promise reading and optional journey review |
| Qwen | The saved model identifier is `qwen/qwen3.8-27b`. Direct Qwen Cloud is a separate optional journey provider |
| OpenAI Python SDK | Client for the OpenAI-compatible Nosana vision endpoint |
| Alook | [Manual handoff](docs/alook.md) through a local note or generated instructions. No automatic posting |

## Repository

| Directory | Contents |
|---|---|
| [trialrun/](trialrun) | Journey and promise controllers, dashboard HTML, integrations and receipt verification |
| [stores/](stores) | FORM Audio and Loop Bikes with journey definitions |
| [demos/](demos) | Standalone HTML recordings, screenshots and saved evidence |
| [scripts/](scripts) | Setup checks, optional provider probes and demo builder |
| [tests/](tests) | Store, agent, packaging and browser regression tests |
| [docs/](docs) | Setup details, evidence, demo walkthroughs and screenshots |

For a short presentation, use the [checkout walkthrough](docs/journeys.md) and [promise walkthrough](docs/promises.md).

## Scope and next steps

The demos use synthetic payments and inspect SQLite writes. They cannot prove an email was sent, a real charge occurred or a third party received data. Promise checks cover one scripted decision screen and focus on records that should require consent. Model choices can vary. The local dashboards are intended for trusted machines.

Next steps include support for more database backends and repeated runs to measure how often shoppers make the same decision. The offline suite does not validate live provider availability or credentials.

## Team and acknowledgements

Built for **Daytona HackSprint Singapore 2026** by Tan Yi Cheng ([@ychengchong](https://github.com/ychengchong)) and Roni ([@MarshyKid](https://github.com/MarshyKid)). This repository combines the [team implementation](https://github.com/MarshyKid/best-daytona-team) with the pre-event shop, provider probes and verification fixtures.

The setup scripts adapt the [HackSprint SG starter](https://github.com/TeckTinkerere/hacksprint-sg-starter). [Inspector](https://github.com/wlu03/Inspector) inspired browser interaction and [A/B GPT](https://github.com/RogutKuba/daytona-hackathon) inspired paired runs.
