"""China-market skills are hidden by default in the Unusual Whales fork."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.agent import uw_skill_filter
from src.agent.skills import SkillsLoader


def _names(tmp_path: Path) -> set[str]:
    return {s.name for s in SkillsLoader(user_skills_dir=tmp_path / "none").skills}


def test_china_skills_hidden_by_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv(uw_skill_filter.ENV_NAME, raising=False)
    names = _names(tmp_path)
    assert not names & uw_skill_filter.CHINA_MARKET_SKILLS
    assert {"unusual-whales", "us-etf-flow", "options-strategy", "multi-factor"} <= names


def test_every_hidden_name_is_a_real_bundled_skill(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv(uw_skill_filter.ENV_NAME, "none")
    assert uw_skill_filter.CHINA_MARKET_SKILLS <= _names(tmp_path)


def test_env_override_and_user_skills(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv(uw_skill_filter.ENV_NAME, "tushare, volatility")
    names = _names(tmp_path)
    assert "volatility" not in names and "tushare" not in names and "akshare" in names

    user = tmp_path / "user" / "tushare"
    user.mkdir(parents=True)
    (user / "SKILL.md").write_text("---\nname: tushare\ndescription: mine\n---\nbody\n", encoding="utf-8")
    loaded = SkillsLoader(user_skills_dir=tmp_path / "user").skills
    assert any(s.name == "tushare" and s.description == "mine" for s in loaded)
