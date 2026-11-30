"""Hide China-market skills in the Unusual Whales fork (US-focused install).

The skill files stay on disk so upstream merges never conflict; the loader just
skips these names from the bundled directory. User-created skills always load.

Override with the ``VIBE_TRADING_HIDDEN_SKILLS`` environment variable: a comma
list replaces the default, and ``none`` (or an empty value) shows every skill.
"""

from __future__ import annotations

import os

ENV_NAME = "VIBE_TRADING_HIDDEN_SKILLS"

# China A-share / HK / Chinese-platform skills with no US use.
CHINA_MARKET_SKILLS = frozenset({
    "adr-hshare",
    "akshare",
    "ashare-pre-st-filter",
    "chanlun",
    "convertible-bond",
    "corporate-events",
    "credit-analysis",
    "eastmoney",
    "etf-analysis",
    "hk-connect-flow",
    "mootdx",
    "sector-rotation",
    "tushare",
    "vnpy-export",
})


def hidden_skills() -> frozenset[str]:
    """Names of bundled skills the loader should skip."""
    raw = os.environ.get(ENV_NAME)
    if raw is None:
        return CHINA_MARKET_SKILLS
    names = {part.strip() for part in raw.split(",") if part.strip()}
    if not names or names == {"none"}:
        return frozenset()
    return frozenset(names)
