from __future__ import annotations

from app.services.security import compute_twilio_signature, verify_twilio_signature


def test_twilio_signature_round_trip() -> None:
    url = "https://example.com/webhooks/twilio"
    params = {
        "Body": "hello",
        "From": "+923001234567",
        "MessageSid": "SM123",
    }
    token = "secret-token"

    signature = compute_twilio_signature(url, params, token)

    assert verify_twilio_signature(url, params, signature, token) is True
    assert verify_twilio_signature(url, params, "wrong", token) is False

