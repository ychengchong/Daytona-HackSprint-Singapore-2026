"""Shared TrialRun settings. Settings are read from the root .env or process environment."""

import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
BASES = {
    "QWEN": "https://ap-southeast-1.maas.qwencloudapi.com/compatible-mode/v1",
    "NOSANA": "https://inference.nosana.com/v1",
}
REQUIRED = {
    "QWEN": ("QWEN_API_KEY", "QWEN_MODEL"),
    "DAYTONA": ("DAYTONA_API_KEY",),
    "NOSANA": ("NOSANA_API_KEY", "NOSANA_MODEL"),
}


def setting(name, default=""):
    value = os.getenv(name)
    if value is None:
        value = dotenv_values(ENV, interpolate=False).get(name)
    value = (value or "").strip()
    return default if value.startswith("paste-") or not value else value


def qwen_enabled():
    return setting("QWEN_ENABLED", "false").lower() == "true"


def missing(provider):
    return [name for name in REQUIRED[provider] if not setting(name)]


def run_script(name, *args):
    """Run a fixed project entry point from the project root."""
    return subprocess.run([sys.executable, "-m", name, *args], cwd=ROOT, check=False).returncode
