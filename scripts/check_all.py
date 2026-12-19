"""Run the offline regression suite. Add --live for sponsor calls that use credits."""

import argparse
import sys

from trialrun.common import run_script
from trialrun.integrations.cloud import active_providers, check_provider

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--live", action="store_true", help="Also run all configured sponsor probes")
args = parser.parse_args()
for script in (
    "scripts.check_setup",
    "tests.test_store",
    "tests.test_journey",
    "tests.test_promises",
    "tests.smoke",
    "tests.test_release",
    "scripts.alook",
):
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
