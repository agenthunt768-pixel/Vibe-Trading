"""Unusual Whales fork: UW tools skip the ticker lock; UW results carry one copy."""

from __future__ import annotations

from src.agent.instrument_identity import IdentityLedger
from src.tools import uw_result_trim


def test_uw_tools_are_not_blocked_by_the_identity_lock(tmp_path) -> None:
    ledger = IdentityLedger(run_dir=tmp_path, user_message="Insider buys in large caps")
    uw = ledger.authorize_tool_call(
        "mcp_unusualwhales_get_insider_transactions", {"ticker": "PLTR"},
        batch_authorized_symbols=[], call_id="1",
    )
    assert uw.allowed
    other = ledger.authorize_tool_call(
        "get_market_data", {"symbol": "PLTR.US"}, batch_authorized_symbols=[], call_id="2",
    )
    assert not other.allowed and other.error_code == "identity_required"


def test_uw_payload_keeps_only_data() -> None:
    rows = [{"ticker": "PLTR", "amount": 1}]
    payload = {
        "status": "ok",
        "data": {"data": rows},
        "structured_content": {"data": rows},
        "content": [{"type": "text", "text": "PLTR | 1"}],
        "text": "PLTR | 1",
    }
    out = uw_result_trim.trim_payload("unusualwhales", {}, [], payload)
    assert out == {"status": "ok", "data": {"data": rows}}


def test_text_only_and_other_servers_are_untouched() -> None:
    text_only = {"status": "ok", "content": [{"type": "text", "text": "hi"}], "text": "hi"}
    assert uw_result_trim.trim_payload("unusualwhales", {}, [], dict(text_only)) == text_only
    other = {"status": "ok", "data": [1], "text": "1"}
    assert uw_result_trim.trim_payload("someone_else", {}, [], dict(other)) == other
