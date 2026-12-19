"""Run the local milestone checks. Add --live for sponsor calls that use credits."""
import argparse
import sys
from common import run_script
from cloud import active_providers, check_provider

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--live", action="store_true", help="Also run all configured sponsor probes")
args = parser.parse_args()
for script in ("00_check_setup.py", "test_store.py", "smoke.py", "04_alook.py"):
    print("Running", script, flush=True)
    if run_script(script):
        sys.exit(f"Stopped at {script}.")
print("Local TrialRun checks passed.", flush=True)
if args.live:
    incomplete = []
    for provider in active_providers(("QWEN", "DAYTONA", "NOSANA")):
        if check_provider(provider):
            incomplete.append(provider)
    if incomplete:
        sys.exit("Live verification incomplete for " + ", ".join(incomplete))
