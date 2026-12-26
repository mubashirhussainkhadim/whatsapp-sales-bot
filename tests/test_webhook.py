from __future__ import annotations

from app.services.security import compute_twilio_signature


def _signature_for(path: str, payload: dict[str, str], settings) -> str:
    return compute_twilio_signature(path, payload, settings.twilio_auth_token)


def test_new_customer_webhook_creates_customer_and_returns_xml(client, app, fake_nim, settings) -> None:
    fake_nim.responses = [
        "Hi there. What are you looking for today?",
    ]
    payload = {
        "From": "+923009999999",
        "Body": "hello",
        "MessageSid": "SM-NEW-1",
        "ProfileName": "Ahsan",
    }
    signature = _signature_for("http://testserver/webhooks/twilio", payload, settings)

    response = client.post(
        "/webhooks/twilio",
        data=payload,
        headers={"X-Twilio-Signature": signature},
    )

    assert response.status_code == 200
    assert "Hi there. What are you looking for today?" in response.text
    assert "<!--" not in response.text

    customer = app.state.repositories.customers.get("+923009999999")
    assert customer is not None
    assert customer.is_new is False
    assert customer.last_seen is not None
    assert len(fake_nim.calls) == 1


def test_returning_customer_context_is_sent_to_nim(client, app, fake_nim, settings) -> None:
    fake_nim.responses = [
        "Here is a suggestion.",
    ]
    payload = {
        "From": "+923001234567",
        "Body": "Need the speaker again",
        "MessageSid": "SM-RET-1",
        "ProfileName": "Sara",
    }
    signature = _signature_for("http://testserver/webhooks/twilio", payload, settings)

    response = client.post(
        "/webhooks/twilio",
        data=payload,
        headers={"X-Twilio-Signature": signature},
    )

    assert response.status_code == 200
    assert len(fake_nim.calls) == 1
    system_context = "\n".join(call["content"] for call in fake_nim.calls[0][:2])
    assert "Sara" in system_context
    assert "budget_under_5000" in system_context
    assert "X1 Portable Speaker" in system_context


def test_duplicate_message_sid_returns_cached_response_without_recalling_nim(
    client,
    fake_nim,
    settings,
) -> None:
    fake_nim.responses = [
        "Hi there, what can I help you with?",
    ]
    payload = {
        "From": "+923009888888",
        "Body": "hello",
        "MessageSid": "SM-DUP-1",
        "ProfileName": "Zain",
    }
    signature = _signature_for("http://testserver/webhooks/twilio", payload, settings)

    first = client.post(
        "/webhooks/twilio",
        data=payload,
        headers={"X-Twilio-Signature": signature},
    )
    second = client.post(
        "/webhooks/twilio",
        data=payload,
        headers={"X-Twilio-Signature": signature},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.text == second.text
    assert len(fake_nim.calls) == 1

