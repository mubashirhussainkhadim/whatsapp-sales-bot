from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Mapping

from .utils import ensure_str_list, safe_json_loads


@dataclass(slots=True)
class ChatMessage:
    role: str
    content: str


@dataclass(slots=True)
class Product:
    id: str
    name: str
    category: str
    price: int
    sizes: list[str] = field(default_factory=list)
    colors: list[str] = field(default_factory=list)
    stock_qty: int = 0
    description: str = ""
    tags: list[str] = field(default_factory=list)
    created_at: str | None = None
    updated_at: str | None = None

    def to_context_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "price": self.price,
            "sizes": list(self.sizes),
            "colors": list(self.colors),
            "stock_qty": self.stock_qty,
            "description": self.description,
            "tags": list(self.tags),
        }


@dataclass(slots=True)
class StoreConfig:
    id: int
    store_name: str
    store_hours: str
    return_policy: str
    payment_methods: list[str] = field(default_factory=list)
    delivery_areas: list[str] = field(default_factory=list)
    promotions: list[str] = field(default_factory=list)
    currency_label: str = "Rs."
    support_phone: str = ""
    created_at: str | None = None
    updated_at: str | None = None

    def to_context_dict(self) -> dict[str, Any]:
        return {
            "store_name": self.store_name,
            "store_hours": self.store_hours,
            "return_policy": self.return_policy,
            "payment_methods": list(self.payment_methods),
            "delivery_areas": list(self.delivery_areas),
            "promotions": list(self.promotions),
            "currency_label": self.currency_label,
            "support_phone": self.support_phone,
        }


@dataclass(slots=True)
class Customer:
    id: int
    phone: str
    name: str | None
    is_new: bool
    last_seen: str | None
    total_orders: int
    total_spent: int
    preferences: list[str] = field(default_factory=list)
    purchase_history: list[dict[str, Any]] = field(default_factory=list)
    notes: str = ""
    created_at: str | None = None
    updated_at: str | None = None

    def to_context_dict(self, wishlist: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "name": self.name,
            "phone": self.phone,
            "is_new": self.is_new,
            "last_seen": self.last_seen,
            "total_orders": self.total_orders,
            "total_spent": self.total_spent,
            "purchase_history": list(self.purchase_history),
            "preferences": list(self.preferences),
            "wishlist": wishlist,
            "notes": self.notes,
        }


@dataclass(slots=True)
class WishlistItem:
    id: int
    customer_phone: str
    product_id: str
    product_name: str
    notes: str
    active: bool
    created_at: str | None = None
    updated_at: str | None = None

    def to_context_dict(self) -> dict[str, Any]:
        return {
            "product_id": self.product_id,
            "product_name": self.product_name,
            "notes": self.notes,
            "active": self.active,
        }


@dataclass(slots=True)
class ConversationMessage:
    id: int
    customer_phone: str
    direction: str
    message_sid: str | None
    body: str
    status: str
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str | None = None
    updated_at: str | None = None

    def to_chat_message(self) -> ChatMessage:
        role = "user" if self.direction == "in" else "assistant"
        return ChatMessage(role=role, content=self.body)


@dataclass(slots=True)
class MemoryUpdate:
    customer_phone: str
    new_preferences: list[str] = field(default_factory=list)
    wishlist_add: list[str] = field(default_factory=list)
    wishlist_remove: list[str] = field(default_factory=list)
    notes: str = ""
    sentiment: str = "neutral"
    follow_up: str = ""

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "MemoryUpdate":
        return cls(
            customer_phone=str(payload.get("customer_phone") or ""),
            new_preferences=ensure_str_list(payload.get("new_preferences")),
            wishlist_add=ensure_str_list(payload.get("wishlist_add")),
            wishlist_remove=ensure_str_list(payload.get("wishlist_remove")),
            notes=str(payload.get("notes") or "").strip(),
            sentiment=str(payload.get("sentiment") or "neutral").strip() or "neutral",
            follow_up=str(payload.get("follow_up") or "").strip(),
        )

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class OrderItem:
    product_id: str
    product_name: str
    size: str | None
    color: str | None
    qty: int
    unit_price: int

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "OrderItem":
        size = payload.get("size")
        color = payload.get("color")
        qty_raw = payload.get("qty", 1)
        price_raw = payload.get("unit_price", 0)
        try:
            qty = int(qty_raw)
        except (TypeError, ValueError):
            qty = 1
        try:
            unit_price = int(price_raw)
        except (TypeError, ValueError):
            unit_price = 0
        return cls(
            product_id=str(payload.get("product_id") or "").strip(),
            product_name=str(payload.get("product_name") or "").strip(),
            size=str(size).strip() if size not in (None, "") else None,
            color=str(color).strip() if color not in (None, "") else None,
            qty=max(qty, 1),
            unit_price=max(unit_price, 0),
        )

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class OrderIntent:
    customer_phone: str
    items: list[OrderItem] = field(default_factory=list)
    delivery_address: str = ""
    payment_method: str = ""
    total: int = 0
    special_notes: str = ""

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "OrderIntent":
        items_payload = payload.get("items") or []
        if isinstance(items_payload, Mapping):
            items_payload = [items_payload]
        items = [
            OrderItem.from_payload(item)
            for item in items_payload
            if isinstance(item, Mapping)
        ]
        total_raw = payload.get("total", 0)
        try:
            total = int(total_raw)
        except (TypeError, ValueError):
            total = 0
        return cls(
            customer_phone=str(payload.get("customer_phone") or "").strip(),
            items=items,
            delivery_address=str(payload.get("delivery_address") or "").strip(),
            payment_method=str(payload.get("payment_method") or "").strip(),
            total=max(total, 0),
            special_notes=str(payload.get("special_notes") or "").strip(),
        )

    def total_amount(self) -> int:
        if self.total:
            return self.total
        return sum(item.qty * item.unit_price for item in self.items)

    def to_payload(self) -> dict[str, Any]:
        return {
            "customer_phone": self.customer_phone,
            "items": [item.to_payload() for item in self.items],
            "delivery_address": self.delivery_address,
            "payment_method": self.payment_method,
            "total": self.total_amount(),
            "special_notes": self.special_notes,
        }


@dataclass(slots=True)
class ParsedAssistantResponse:
    visible_text: str
    memory_update: MemoryUpdate | None
    order_intent: OrderIntent | None
    escalate: bool
    raw_text: str


@dataclass(slots=True)
class IncomingMessage:
    phone: str
    profile_name: str | None
    body: str
    message_sid: str
    raw_payload: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class BotResult:
    visible_text: str
    twiml_xml: str
    parsed: ParsedAssistantResponse
    duplicate: bool = False
    escalated: bool = False
    response_record_id: int | None = None


@dataclass(slots=True)
class EscalationRecord:
    id: int
    customer_phone: str
    reason: str
    payload: dict[str, Any]
    status: str
    created_at: str
    resolved_at: str | None = None

