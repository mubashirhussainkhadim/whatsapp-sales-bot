from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import httpx

from ..config import Settings
from ..models import ChatMessage


class NimClientError(RuntimeError):
    pass


@dataclass(slots=True)
class NimClient:
    settings: Settings
    client: httpx.AsyncClient | None = None

    async def generate(self, messages: Sequence[ChatMessage]) -> str:
        payload = {
            "model": self.settings.nim_model,
            "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
            "temperature": 0.4,
            "max_tokens": 512,
        }
        headers = {
            "Content-Type": "application/json",
        }
        if self.settings.nim_api_key:
            headers["Authorization"] = f"Bearer {self.settings.nim_api_key}"

        if self.client is not None:
            response = await self.client.post(
                self.settings.nim_api_url,
                json=payload,
                headers=headers,
            )
        else:
            timeout = httpx.Timeout(self.settings.nim_timeout_seconds)
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    self.settings.nim_api_url,
                    json=payload,
                    headers=headers,
                )

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise NimClientError(str(exc)) from exc

        data = response.json()
        return self._extract_content(data)

    def _extract_content(self, data: object) -> str:
        if isinstance(data, dict):
            choices = data.get("choices")
            if isinstance(choices, list) and choices:
                first = choices[0]
                if isinstance(first, dict):
                    message = first.get("message")
                    if isinstance(message, dict) and isinstance(message.get("content"), str):
                        return message["content"]
                    if isinstance(first.get("text"), str):
                        return first["text"]
            output = data.get("output")
            if isinstance(output, dict) and isinstance(output.get("text"), str):
                return output["text"]
            if isinstance(data.get("message"), dict):
                message = data["message"]
                if isinstance(message.get("content"), str):
                    return message["content"]
            if isinstance(data.get("content"), str):
                return data["content"]
        raise NimClientError("NIM response did not include assistant content")

