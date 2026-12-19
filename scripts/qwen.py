"""Optional live Qwen probe. Requires QWEN_ENABLED=true and uses provider credits."""

import sys

from trialrun.integrations.cloud import check_provider

if __name__ == "__main__":
    sys.exit(check_provider("QWEN", " ".join(sys.argv[1:]) or None))
