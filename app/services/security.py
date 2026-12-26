from __future__ import annotations

from base64 import b64encode
from hashlib import sha1
import hmac
from typing import Mapping


def compute_twilio_signature(
    url: str,
    params: Mapping[str, str],
    auth_token: str,
) -> str:
    pieces: list[str] = [url]
    for key in sorted(params.keys()):
        pieces.append(key)
        pieces.append(str(params[key]))
    digest = hmac.new(
        auth_token.encode("utf-8"),
        "".join(pieces).encode("utf-8"),
        sha1,
    ).digest()
    return b64encode(digest).decode("utf-8")


def verify_twilio_signature(
    url: str,
    params: Mapping[str, str],
    signature: str | None,
    auth_token: str,
) -> bool:
    if not auth_token:
        return True
    if not signature:
        return False
    expected = compute_twilio_signature(url, params, auth_token)
    return hmac.compare_digest(expected, signature)

