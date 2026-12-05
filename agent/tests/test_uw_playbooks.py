"""Unusual Whales fork: the UW scheduled-research playbooks load and schedule."""

from __future__ import annotations

import re
from zoneinfo import ZoneInfo

import pytest

from src.scheduled_research.models import JobStatus, validate_schedule
from src.scheduled_research.playbooks import (
    _UW_PLAYBOOK_DIR,
    build_job,
    get_playbook,
    list_playbooks,
    playbook_dirs,
)

NOW_MS = 1785585600000
SLUG = "uw-opportunity-scan"


@pytest.fixture(autouse=True)
def _uw_playbooks_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VIBE_TRADING_UW_PLAYBOOKS", "1")


def test_uw_dir_is_searched_after_bundled() -> None:
    dirs = playbook_dirs()
    assert dirs[-1] == _UW_PLAYBOOK_DIR


def test_env_zero_hides_uw_playbooks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VIBE_TRADING_UW_PLAYBOOKS", "0")
    assert _UW_PLAYBOOK_DIR not in playbook_dirs()
    assert SLUG not in {p.slug for p in list_playbooks()}


def test_listed_with_the_bundled_catalogue() -> None:
    assert SLUG in {p.slug for p in list_playbooks()}


def test_schedule_and_timezone() -> None:
    playbook = get_playbook(SLUG)
    validate_schedule(playbook.suggested_schedule)
    assert ZoneInfo(playbook.suggested_timezone)
    assert tuple(playbook.markets) == ("us",)


def test_renders_and_schedules() -> None:
    job = build_job(SLUG, now_ms=NOW_MS)
    assert job.status is JobStatus.PENDING
    assert "{{" not in job.prompt
    assert "~/.vibe-trading/uploads/uw-scan/flags.json" in job.prompt
    assert job.next_run_at > NOW_MS


def test_variables_override() -> None:
    job = build_job(SLUG, now_ms=NOW_MS, variables={"top_n": "3", "min_premium": "500000"})
    assert "`Top 3`" in job.prompt
    assert '`min_premium` "500000"' in job.prompt


def test_keeps_upstream_playbook_rules() -> None:
    body = get_playbook(SLUG).body
    unwrapped = " ".join(body.split())
    assert "run environment" in body
    assert not re.search(r"\b20\d\d-\d\d-\d\d\b", body)
    assert "## When data is missing" in body and "Data gaps" in body
    assert "No buy, sell, or hold calls" in unwrapped
    assert "Do not place, modify, or cancel any order" in unwrapped
    assert "## Verdict" in body


def test_state_file_is_readable_and_writable_without_shell(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scheduled runs get no shell, so read_file and write_file must both reach it."""
    from pathlib import Path

    from src.tools.path_utils import allowed_file_roots, allowed_write_roots

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("VIBE_TRADING_HOME", raising=False)
    state = (Path(get_playbook(SLUG).variables["scan_dir"]).expanduser() / "flags.json").resolve()
    assert any(state.is_relative_to(root) for root in allowed_write_roots())
    assert any(state.is_relative_to(root) for root in allowed_file_roots())


OI_SLUG = "uw-oi-opportunities"


def test_oi_playbook_loads_and_schedules() -> None:
    playbook = get_playbook(OI_SLUG)
    validate_schedule(playbook.suggested_schedule)
    assert ZoneInfo(playbook.suggested_timezone)
    job = build_job(OI_SLUG, now_ms=NOW_MS)
    assert "{{" not in job.prompt
    assert "~/.vibe-trading/uploads/oi-opps/history.json" in job.prompt
    assert "mcp_unusualwhales_get_open_interest_changes" in job.prompt


def test_oi_playbook_keeps_upstream_rules() -> None:
    body = get_playbook(OI_SLUG).body
    unwrapped = " ".join(body.split())
    assert "run environment" in body
    assert not re.search(r"\b20\d\d-\d\d-\d\d\b", body)
    assert "## When data is missing" in body and "Data gaps" in body
    assert "No buy, sell, or hold calls" in unwrapped
    assert "Do not place, modify, or cancel any order" in unwrapped
    assert body.rstrip().count("## Verdict") == 1
