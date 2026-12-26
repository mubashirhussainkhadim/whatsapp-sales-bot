from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Iterable
import json

from ..models import ChatMessage
from ..utils import json_dumps


def load_master_prompt(prompt_path: Path, store_name: str) -> str:
    prompt = prompt_path.read_text(encoding="utf-8")
    return prompt.replace("[STORE_NAME]", store_name)


def build_context_block(
    customer_context: dict[str, Any],
    inventory_context: list[dict[str, Any]],
    store_config: dict[str, Any],
    current_date: str | None = None,
) -> str:
    payload = [
        "---",
        f"CUSTOMER_CONTEXT: {json_dumps(customer_context)}",
        f"INVENTORY_CONTEXT: {json_dumps(inventory_context)}",
        f"STORE_CONFIG: {json_dumps(store_config)}",
        f"CURRENT_DATE: {current_date or date.today().isoformat()}",
        "---",
    ]
    return "\n".join(payload)


def build_chat_messages(
    master_prompt: str,
    context_block: str,
    history: Iterable[ChatMessage],
    current_message: str,
) -> list[ChatMessage]:
    messages = [
        ChatMessage(role="system", content=master_prompt),
        ChatMessage(role="system", content=context_block),
    ]
    messages.extend(history)
    messages.append(ChatMessage(role="user", content=current_message))
    return messages


def serialise_history(history: Iterable[ChatMessage]) -> list[dict[str, str]]:
    return [{"role": message.role, "content": message.content} for message in history]

