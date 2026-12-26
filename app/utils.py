from __future__ import annotations

from datetime import datetime, date, timezone
from pathlib import Path
from typing import Any
import json
import re
from urllib.parse import parse_qs
from xml.sax.saxutils import escape

from fastapi import Request


MAX_WHATSAPP_LINES = 4
MAX_WHATSAPP_CHARS = 900


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().isoformat(timespec="seconds")


def today_iso() -> str:
    return date.today().isoformat()


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def safe_json_loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def ensure_str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        items = [part.strip() for part in value.replace("\n", ",").split(",")]
        return [item for item in items if item]
    if isinstance(value, (list, tuple, set)):
        result: list[str] = []
        for item in value:
            if item is None:
                continue
            text = str(item).strip()
            if text:
                result.append(text)
        return result
    text = str(value).strip()
    return [text] if text else []


def merge_unique_strings(existing: list[str], additions: list[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for item in [*existing, *additions]:
        key = item.strip()
        if not key or key in seen:
            continue
        seen.add(key)
        merged.append(key)
    return merged


def format_currency(amount: int | float, currency_label: str) -> str:
    if isinstance(amount, float) and amount.is_integer():
        amount = int(amount)
    if isinstance(amount, float):
        amount_text = f"{amount:,.2f}"
    else:
        amount_text = f"{amount:,}"
    return f"{currency_label} {amount_text}"


def split_text_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    candidates = [part.strip() for part in re.split(r"[,\n]+", raw)]
    return [item for item in candidates if item]


def normalize_whatsapp_text(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"\r\n?", "\n", cleaned)
    lines = [line.strip() for line in cleaned.split("\n")]
    lines = [line for line in lines if line]
    if len(lines) > MAX_WHATSAPP_LINES:
        head = lines[: MAX_WHATSAPP_LINES - 1]
        tail = " ".join(lines[MAX_WHATSAPP_LINES - 1 :])
        lines = [*head, tail]
    result = "\n".join(lines).strip()
    if len(result) > MAX_WHATSAPP_CHARS:
        result = result[: MAX_WHATSAPP_CHARS - 3].rstrip() + "..."
    return result


def render_twiml_message(message: str) -> str:
    escaped = escape(message)
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escaped}</Message></Response>'


async def read_request_payload(request: Request) -> dict[str, str]:
    body = await request.body()
    if not body:
        return {}

    content_type = request.headers.get("content-type", "").lower()
    if "application/json" in content_type:
        data = json.loads(body.decode("utf-8"))
        if isinstance(data, dict):
            return {str(key): "" if value is None else str(value) for key, value in data.items()}
        return {"body": json.dumps(data)}

    parsed = parse_qs(body.decode("utf-8"), keep_blank_values=True)
    payload: dict[str, str] = {}
    for key, values in parsed.items():
        payload[key] = values[0] if values else ""
    return payload


def resolve_master_prompt(path: Path, store_name: str) -> str:
    prompt = path.read_text(encoding="utf-8")
    return prompt.replace("[STORE_NAME]", store_name)

