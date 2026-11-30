"""Trim wide Unusual Whales MCP results before they reach the model (UW fork).

Some UW tools, such as ``get_stock_screener``, return about 100 fields per row.
Ten rows come to about 170 KB, far above ``TOOL_RESULT_LIMIT``, so the agent
gets the result split into many parts and spends turns re-reading them.

For tools on the ``unusualwhales`` MCP server, rows wider than
``WIDE_ROW_FIELDS`` are cut down to:

* identity and headline columns (ticker, date, close, volumes, premiums...),
* every column the call itself referenced (``min_x``/``max_x`` filters and
  names inside string arguments such as ``query`` or ``order``),
* any columns the model asks for with the optional ``fields`` argument.

When ``data`` is present, duplicate ``structured_content``/``content``/``text``
copies are dropped so one result is carried once.

The result says what was dropped and lists the available columns once, so the
model can call again with ``fields`` when it needs more. Narrow results and
other MCP servers pass through unchanged.
"""

from __future__ import annotations

import copy
import json
import re
from typing import Any

UW_SERVER_NAME = "unusualwhales"
FIELDS_ARGUMENT = "fields"
WIDE_ROW_FIELDS = 30

_CORE_FIELDS = (
    "ticker",
    "symbol",
    "issue_type",
    "sector",
    "date",
    "close",
    "prev_close",
    "marketcap",
    "call_volume",
    "put_volume",
    "call_premium",
    "put_premium",
    "net_premium",
    "net_call_premium",
    "net_put_premium",
)
_TOKEN = re.compile(r"[a-z][a-z0-9_]*")
_BOUND_PREFIX = re.compile(r"^(?:min|max)_")


def is_uw_tool(server_name: str | None) -> bool:
    """Whether a tool comes from the Unusual Whales MCP server."""
    return (server_name or "").strip().lower() == UW_SERVER_NAME


def extend_parameters(server_name: str | None, parameters: dict[str, Any]) -> dict[str, Any]:
    """Add the optional local ``fields`` argument to a UW tool schema."""
    if not is_uw_tool(server_name) or not isinstance(parameters, dict):
        return parameters
    props = parameters.get("properties")
    if not isinstance(props, dict) or FIELDS_ARGUMENT in props:
        return parameters
    extended = copy.deepcopy(parameters)
    extended["properties"][FIELDS_ARGUMENT] = {
        "type": "array",
        "items": {"type": "string"},
        "description": (
            "Optional, handled locally: extra result columns to keep when a wide "
            "result is trimmed. Columns used in filters or ordering are kept automatically."
        ),
    }
    return extended


def split_fields(server_name: str | None, arguments: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Remove the local ``fields`` argument before forwarding to UW."""
    if not is_uw_tool(server_name) or FIELDS_ARGUMENT not in arguments:
        return arguments, []
    remaining = dict(arguments)
    raw = remaining.pop(FIELDS_ARGUMENT)
    if isinstance(raw, str):
        raw = [part for part in re.split(r"[\s,]+", raw) if part]
    fields = [str(item).strip() for item in raw or [] if str(item).strip()]
    return remaining, fields


def _referenced(arguments: dict[str, Any]) -> set[str]:
    """Column names the call refers to through its argument names and values."""
    names: set[str] = set()
    for key, value in arguments.items():
        names.add(key)
        names.add(_BOUND_PREFIX.sub("", key))
        if isinstance(value, str):
            names.update(_TOKEN.findall(value.lower()))
        elif isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, str):
                    names.update(_TOKEN.findall(item.lower()))
    return names


def _wide_rows(value: Any) -> list[dict[str, Any]] | None:
    return value if (
        isinstance(value, list)
        and value
        and all(isinstance(row, dict) for row in value)
        and max(len(row) for row in value) > WIDE_ROW_FIELDS
    ) else None


def _find_rows(container: Any) -> tuple[Any, Any] | None:
    """Locate the first wide row list: returns (parent, key) so it can be replaced."""
    if isinstance(container, dict):
        for key, value in container.items():
            if _wide_rows(value) is not None:
                return container, key
        for value in container.values():
            if isinstance(value, (dict, list)) and not isinstance(value, str):
                found = _find_rows(value)
                if found:
                    return found
    elif isinstance(container, list) and _wide_rows(container) is None:
        for value in container:
            if isinstance(value, dict):
                found = _find_rows(value)
                if found:
                    return found
    return None


def _trim_value(value: Any, arguments: dict[str, Any], fields: list[str]) -> tuple[Any, dict[str, Any] | None]:
    """Trim the first wide row list inside ``value``; returns (value, note)."""
    if _wide_rows(value) is not None:
        holder: dict[str, Any] = {"rows": value}
        found = (holder, "rows")
    else:
        holder = None
        found = _find_rows(value)
    if not found:
        return value, None
    parent, key = found
    rows: list[dict[str, Any]] = parent[key]
    available: list[str] = []
    for row in rows:
        for name in row:
            if name not in available:
                available.append(name)
    wanted = set(_CORE_FIELDS) | _referenced(arguments) | set(fields)
    keep = [name for name in available if name in wanted]
    parent[key] = [{name: row[name] for name in keep if name in row} for row in rows]
    note = {
        "kept_fields": keep,
        "dropped_field_count": len(available) - len(keep),
        "available_fields": available,
        "hint": "Wide rows were trimmed. Call again with fields=[...] to keep other columns.",
    }
    return (parent["rows"] if holder is not None else value), note


def trim_payload(server_name: str | None, arguments: dict[str, Any], fields: list[str], payload: Any) -> Any:
    """Trim wide row lists in a normalized UW MCP payload."""
    if not is_uw_tool(server_name) or not isinstance(payload, dict) or payload.get("status") != "ok":
        return payload
    note = None
    for key in ("data", "structured_content"):
        if key in payload:
            payload[key], key_note = _trim_value(payload[key], arguments, fields)
            note = note or key_note
    text = payload.get("text")
    if isinstance(text, str) and len(text) > 2_000:
        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = None
        if parsed is not None:
            parsed, text_note = _trim_value(parsed, arguments, fields)
            if text_note:
                payload["text"] = json.dumps(parsed, ensure_ascii=False)
                note = note or text_note
                if isinstance(payload.get("content"), list):
                    payload["content"] = [
                        block for block in payload["content"]
                        if not (isinstance(block, dict) and block.get("type") == "text")
                    ]
    if note:
        payload["uw_trim"] = note
    return drop_duplicate_copies(payload)


def drop_duplicate_copies(payload: dict[str, Any]) -> dict[str, Any]:
    """Keep only ``data`` when a UW result also repeats it as text.

    UW tools answer with the same rows in ``data``/``structured_content`` and
    again as a formatted ``content`` text block (and the joined ``text``), which
    the generic compaction keeps because the text is not byte-identical JSON.
    Three copies push even a ten-row result past ``TOOL_RESULT_LIMIT``.
    """
    data = payload.get("data")
    if data in (None, "", [], {}):
        return payload
    for key in ("structured_content", "content", "text"):
        payload.pop(key, None)
    return payload
