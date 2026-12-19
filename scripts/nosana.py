"""Check Nosana inference with one message. Uses provider credits."""

import sys

from trialrun.integrations.cloud import check_provider

if __name__ == "__main__":
    sys.exit(check_provider("NOSANA", " ".join(sys.argv[1:]) or None))
