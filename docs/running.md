# Developer guide

Use Python 3.12, an activated virtual environment and the [root setup](../README.md#quick-start). On Windows you can replace `python` with `.\.venv\Scripts\python.exe` to skip activation. Run commands from the repository root. Do not expose these demo servers publicly.

## Offline paths

| Command | Purpose |
|---|---|
| `python -m scripts.check_setup` | Check versions, file availability and Chromium. Prints configuration status without credentials. |
| `python -m scripts.check_all` | Run the offline suite, including browser checks, sandbox payload tests and a local review note. |
| `python -m trialrun` | Serve the checkout dashboard on 127.0.0.1 port 8787. Use `--open` to launch a browser. |
| `python -m trialrun.promises --no-open` | Serve the promise report on 127.0.0.1 port 8900. Browse recorded examples without starting checks. |
| `python -m stores.form.shop` | Serve FORM Audio on port 8765. The Windows shortcut is [Start-Windows.bat](../scripts/Start-Windows.bat). |
| `python -m stores.loop.loop` | Serve Loop Bikes on port 8765. Stop FORM Audio first. |
| `python -m trialrun.verification.verify` | Inspect the latest completed FORM Audio order. Append a run UUID to inspect one attempt. |

For FORM Audio, open [guest](http://127.0.0.1:8765/?mode=guest), [silent signup](http://127.0.0.1:8765/?mode=silent&newsletter=1), [mandatory registration](http://127.0.0.1:8765/?mode=wall) or [extra steps](http://127.0.0.1:8765/?mode=guest&flow=long). Standalone stores use local SQLite files beside their sources. Set `SHOP_DB` to use a different disposable file. Browser regressions use temporary databases. The verifier reports the previous completed order after a blocked attempt unless you supply the specific run UUID.

## Live configuration

Copy [.env.example](../.env.example) to a private `.env` at the repository root. Existing process variables take precedence. Leave unused values empty. Restart both dashboards after changing settings. Do not commit credentials, generated reports or browser data.

| Variable | Required for |
|---|---|
| `NOSANA_API_KEY`, `NOSANA_MODEL` | Nosana decisions, journey summaries and promise reading. Promise reading needs a vision-capable model. |
| `DAYTONA_API_KEY` | Remote journey workers and all new promise checks |
| `QWEN_ENABLED=true`, `QWEN_API_KEY`, `QWEN_MODEL` | Optional direct Qwen Cloud journey decisions |
| `NOSANA_BASE_URL`, `QWEN_BASE_URL` | Optional endpoint overrides. The [settings module](../trialrun/common.py) supplies the defaults. |

**Credit use starts with a live action.** Choosing Local only changes where Chromium runs. The model still receives synthetic interface text. Journey review attempts a separate Nosana call when configured. Promise reading sends a screenshot, controls and schema to the configured Nosana endpoint. Retries can generate additional requests.

## Live entry points

The following provider calls were not exercised during the release checks.

- **Checkout lab** offers scenario, shopper, model and browser selection. Start with one shopper. The CLI equivalent is `python -m trialrun.journey.engine silent NOSANA Local James`.
- **Promise verification** starts a new run with **Check the app**. The CLI equivalent is `python -m trialrun.promises.check --app shop`. Use `--app loop` for Loop Bikes, `--fixed` to patch the uploaded copy or `--chat` for a compact report. Exit codes 0, 1 and 2 indicate kept, broken and inconclusive or failed checks respectively.
- **Daytona lifecycle** uses a disposable journey sandbox and a persistent promise base named `trialrun-base-1`. The checker removes working forks on completion. The base remains available for reuse. Check the Daytona dashboard for leftovers after interruption and remove the base there when finished. The optional `prepare` CLI command prepares the base. Starting the promise dashboard with `--warm` also attempts cleanup of matching forks older than ten minutes. Coordinate this with teammates first.
- **Individual probes** are `python -m scripts.qwen`, `python -m scripts.nosana` and `python -m scripts.daytona_browser`. The first two accept an optional message. `python -m trialrun.integrations.cloud models` checks enabled model providers. Its `browser` command runs the remote smoke test. `python -m scripts.check_all --live` adds provider checks to the offline suite.

## Recordings and exports

Dashboard runs live in `runs/<id>/` and promise runs in `runs/promises/<id>/`. Scripted screenshots and JSON go to `runs/smoke/`. All are ignored.

1. Use **Save replay** in the checkout dashboard or run `python -m trialrun export RUN_ID SECOND_RUN_ID` with real completed IDs to write `exports/TrialRun-demo.html`.
2. Run `python -m scripts.build_team_demo` to combine that export, or the bundled checkout replay when no export exists, with the four bundled promise recordings. The output is `exports/TrialRun-TEAM.html`.
3. To use fresh promise evidence, supply `runs/promises` as the builder argument. Include a completed original and fixed report for each store. The builder also accepts a directory containing a `samples` folder.

Review recordings before sharing. They contain screenshots, model text, receipt IDs and sandbox metadata. Keep the original [offline demo](../demos/TrialRun-TEAM.html) as a reproducible reference.

## Extending the fixtures

See [FORM Audio](../stores/form/journey.json) and [Loop Bikes](../stores/loop/journey.json). Each trusted manifest names the flat files to upload, server command, decision point, completion text and optional source replacement. Register a new manifest in [APPS](../trialrun/promises/check.py). The browser driver expects the store to use the SQLite file named by `SHOP_DB`. Keep secrets out of the fixture directory and its upload list.
