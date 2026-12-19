# TrialRun

**Tests check that your code works. TrialRun checks that your app is telling the truth.**

A checkout can say "No account required" and still quietly create an account. The page looks fine, so nobody notices. TrialRun reads the promises on a screen, forks the live app in Daytona, makes a different choice in each copy, and compares what was saved.

![TrialRun catching a broken promise](samples/report.png)

**Why it matters:** in September 2025, Amazon [agreed to pay $2.5 billion](https://www.pbs.org/newshour/economy/amazon-to-pay-2-5-billion-to-settle-ftc-allegations-it-duped-customers-into-enrolling-in-prime) to settle US claims that it enrolled people in Prime without their consent. It did not admit wrongdoing. TrialRun looks for that gap between what a screen says and what an app does, before a release goes out.

## Run it

Set up Python once by following [the practice shop guide](../../README.md#run-the-shop-on-macos-or-windows). Install the additional reader dependency from the repository root with `python -m pip install -r practice/TrialRun/requirements.txt` inside the activated environment. For live checks, put `DAYTONA_API_KEY`, `NOSANA_API_KEY` and `NOSANA_MODEL` in a `.env` file here or in the repository root. Then, from this folder:

| | macOS | Windows |
|---|---|---|
| Live report page | `../../.venv/bin/python app.py` | `..\..\.venv\Scripts\python.exe app.py` |
| Terminal only | `../../.venv/bin/python trialrun.py` | `..\..\.venv\Scripts\python.exe trialrun.py` |
| Offline tests, no credits used | `../../.venv/bin/python test_trialrun.py` | `..\..\.venv\Scripts\python.exe test_trialrun.py` |

The very first check takes about 45 seconds longer, because it installs a browser in a Daytona sandbox that later checks reuse. After that, a check takes about 25 seconds.

If a Mac reports `CERTIFICATE_VERIFY_FAILED`, open your Python folder in Applications and run `Install Certificates.command`, or use Homebrew's Python.

## How it works

| Step | What happens | Who does it |
|---|---|---|
| 1. Start | Fork a clean sandbox and upload the current code | Daytona |
| 2. Walk | Open the app in a real browser and stop where the customer chooses | Daytona |
| 3. Read | Find each promise on the screen, and the choices that rely on it or opt out of it | Qwen 3.8 on Nosana |
| 4. Fork | Copy the live sandbox: same cart, same page, same database, browser still open | Daytona |
| 5. Choose | Click something different in each copy and finish the order | Daytona |
| 6. Compare | Check the saved records against the promise | Plain code |

**The AI reads, but it never judges.** A promise is dropped unless its exact words are on the screen and its buttons exist. The verdict comes from comparing database records in [judge.py](judge.py).

| Verdict | Meaning |
|---|---|
| `BROKEN` | The customer relied on the promise and the record was saved anyway |
| `KEPT` | Nothing was saved, and opting in did save something, which shows the test can fail |
| `UNPROVEN` | Nothing was saved either way, so this run cannot tell |

## Use it on every change

`trialrun.py` exits with 0 when every promise is kept, 1 when one is broken and 2 when it could not tell, so a build can stop on a broken promise just as it stops on a failing test.

**In Alook:** run `trialrun.py alook` and paste what it prints into a new agent's instructions. Teammates can then ask that agent in a channel whether the shop is safe to ship.

## Check a different app

TrialRun comes with two demo apps. Choose one at the top of the report page, or with `trialrun.py --app loop`.

| App | The promise it breaks |
|---|---|
| FORM Audio, a headphone shop | "No account required." |
| Loop Bikes, a bike-share day pass | "You won't be signed up for Loop Plus unless you join." |

They share no code, wording or database tables, and TrialRun has no special rules for either. To add your own, write a file like [examples/loop/journey.json](examples/loop/journey.json) and list it in `APPS` in `trialrun.py`. It says which files to upload, how to reach the screen, which button finishes, and what the last page says. Today the app must be a Python web app that saves to the SQLite file named in `SHOP_DB`.

## Limits

- Both demo apps are our own, and each has one planted bug.
- TrialRun checks one screen per run, and only promises that something will *not* be saved.
- It sees what reaches the database. It cannot see an email being sent or data going to another company.
- The route to the screen is scripted in the journey file. The AI finds the promises and the choices.

## What was built when

- **Before the event:** the [shared practice shop](../../README.md) at the repository root and its checks (`shop.py`, `index.html`, `products.json`, `verify.py`, `smoke.py`, `test_store.py`, `cloud.py`).
- **During the event:** TrialRun itself (`trialrun.py`, `reader.py`, `judge.py`, `driver.py`, `journey.json`, `app.py`, `report.html`, `test_trialrun.py`), the Loop Bikes example and the shop's newsletter promise.
