"""Shared paths and config loading. No LLM calls anywhere in scripts/."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
RUNS_DIR = ROOT / "runs"
SETUP_FILE = CONFIG_DIR / "setup.yaml"
REASONS_FILE = CONFIG_DIR / "reasons.yaml"
PLATFORMS_FILE = CONFIG_DIR / "platforms.yaml"
DB_FILE = Path(os.environ.get("DROPOFF_DB", DATA_DIR / "memory.db"))

# Secrets never live in the project. They live here (or wherever DROPOFF_SECRETS_DIR points).
SECRETS_DIR = Path(os.environ.get("DROPOFF_SECRETS_DIR", Path.home() / ".config" / "dropoff-agent"))
SECRETS_FILE = SECRETS_DIR / "secrets.yaml"

REFRESH_AFTER_DAYS = 120  # ~4 months


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def today() -> str:
    return datetime.now().strftime("%d %b %Y")


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_setup() -> dict:
    return load_yaml(SETUP_FILE)


def load_reasons() -> dict:
    return load_yaml(REASONS_FILE)["reasons"]


def load_platforms() -> dict:
    return load_yaml(PLATFORMS_FILE)["platforms"]


def load_secrets() -> dict:
    return load_yaml(SECRETS_FILE)


def platform_key(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


def platform_prefix(name: str) -> str:
    plats = load_platforms()
    key = platform_key(name)
    if key in plats and plats[key].get("prefix"):
        return plats[key]["prefix"]
    letters = "".join(c for c in name.upper() if c.isalpha())
    return (letters[:3] or "UNK").ljust(3, "X")


def company_teams() -> list[str]:
    return [t["name"] for t in load_setup().get("teams", [])]


def team_for_reason(reason: str) -> str:
    """Map a reason category to its owning team, or 'Unassigned' if the company lacks that team."""
    reasons = load_reasons()
    if reason not in reasons:
        raise ValueError(f"Unknown reason category: {reason!r}. Use one of: {', '.join(reasons)}")
    team = reasons[reason]["team"]
    teams = company_teams()
    if teams and team not in teams:
        return "Unassigned"
    return team
