from __future__ import annotations

from app.services.parser import parse_assistant_response


def test_parse_assistant_response_extracts_hidden_blocks() -> None:
    raw = """
    Hi there, here are the details.

    <!--MEMORY_UPDATE
    {
      "customer_phone": "+923001111111",
      "new_preferences": ["size_M", "prefers_cotton"],
      "wishlist_add": ["EL-2001"],
      "wishlist_remove": [],
      "notes": "Looking for a gift speaker",
      "sentiment": "positive",
      "follow_up": "Check back tomorrow"
    }
    -->

    <!--ORDER_INTENT
    {
      "customer_phone": "+923001111111",
      "items": [
        {
          "product_id": "EL-2001",
          "product_name": "X1 Portable Speaker",
          "size": null,
          "color": "black",
          "qty": 1,
          "unit_price": 4500
        }
      ],
      "delivery_address": "123 Main Street",
      "payment_method": "COD",
      "total": 4500,
      "special_notes": "Call on arrival"
    }
    -->

    <!--ESCALATE-->
    """

    parsed = parse_assistant_response(raw)

    assert parsed.visible_text == "Hi there, here are the details."
    assert parsed.memory_update is not None
    assert parsed.memory_update.customer_phone == "+923001111111"
    assert parsed.memory_update.new_preferences == ["size_M", "prefers_cotton"]
    assert parsed.memory_update.wishlist_add == ["EL-2001"]
    assert parsed.order_intent is not None
    assert parsed.order_intent.customer_phone == "+923001111111"
    assert parsed.order_intent.total_amount() == 4500
    assert parsed.order_intent.items[0].product_name == "X1 Portable Speaker"
    assert parsed.escalate is True

