"""Run the fixed TrialRun Chromium tests in a disposable Daytona v2 sandbox."""

import sys

from trialrun.integrations.cloud import check_provider

if __name__ == "__main__":
    sys.exit(check_provider("DAYTONA"))
