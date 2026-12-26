from __future__ import annotations

from app.models import IncomingMessage


def test_prompt_assembly_includes_live_context(app) -> None:
    service = app.state.bot_service
    customer = app.state.repositories.customers.get("+923001234567")
    assert customer is not None

    messages = service._build_prompt_messages(
        customer,
        IncomingMessage(
            phone=customer.phone,
            profile_name=customer.name,
            body="hi again",
            message_sid="SM-PROMPT-1",
            raw_payload={"Body": "hi again"},
        ),
    )

    assert messages[0].role == "system"
    assert "WHATSAPP AI SALES BOT" in messages[0].content
    assert messages[1].role == "system"
    assert "CUSTOMER_CONTEXT" in messages[1].content
    assert "Sara" in messages[1].content
    assert "budget_under_5000" in messages[1].content
    assert "X1 Portable Speaker" in messages[1].content
    assert "STORE_CONFIG" in messages[1].content
    assert "CURRENT_DATE" in messages[1].content
    assert messages[-1].role == "user"
    assert messages[-1].content == "hi again"

