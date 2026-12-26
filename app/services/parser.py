from __future__ import annotations

import json
import re
from typing import Any, Callable, TypeVar

from ..models import (
    MemoryUpdate,
    OrderIntent,
    ParsedAssistantResponse,
)
from ..utils import normalize_whatsapp_text


T = TypeVar("T")

MEMORY_BLOCK_RE = re.compile(
    r"<!--\s*MEMORY_UPDATE\s*(\{.*?\})\s*-->",
    re.IGNORECASE | re.DOTALL,
)
ORDER_BLOCK_RE = re.compile(
    r"<!--\s*ORDER_INTENT\s*(\{.*?\})\s*-->",
    re.IGNORECASE | re.DOTALL,
)
ESCALATE_RE = re.compile(r"<!--\s*ESCALATE\s*-->", re.IGNORECASE)
ANY_COMMENT_RE = re.compile(r"<!--.*?-->", re.IGNORECASE | re.DOTALL)


def _extract_payload(
    text: str,
    pattern: re.Pattern[str],
    factory: Callable[[dict[str, Any]], T],
) -> T | None:
    match = pattern.search(text)
    if not match:
        return None
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return factory(payload)


def parse_assistant_response(raw_text: str) -> ParsedAssistantResponse:
    memory_update = _extract_payload(raw_text, MEMORY_BLOCK_RE, MemoryUpdate.from_payload)
    order_intent = _extract_payload(raw_text, ORDER_BLOCK_RE, OrderIntent.from_payload)
    escalate = bool(ESCALATE_RE.search(raw_text))
    visible_text = ANY_COMMENT_RE.sub("", raw_text)
    visible_text = normalize_whatsapp_text(visible_text)
    return ParsedAssistantResponse(
        visible_text=visible_text,
        memory_update=memory_update,
        order_intent=order_intent,
        escalate=escalate,
        raw_text=raw_text,
    )

