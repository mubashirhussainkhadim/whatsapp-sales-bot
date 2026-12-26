from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable
import json

from ..config import Settings
from ..models import (
    BotResult,
    ChatMessage,
    Customer,
    IncomingMessage,
    MemoryUpdate,
    OrderIntent,
    ParsedAssistantResponse,
    Product,
)
from ..repositories import RepositoryBundle
from ..services.nim import NimClient, NimClientError
from ..services.parser import parse_assistant_response
from ..services.prompt import build_chat_messages, build_context_block, load_master_prompt
from ..utils import format_currency, render_twiml_message, today_iso, utc_now_iso


ESCALATION_MESSAGE = (
    "I want to make sure this is handled properly - let me connect you with "
    "one of our team members right away. They'll be with you shortly."
)


@dataclass(slots=True)
class BotService:
    settings: Settings
    repositories: RepositoryBundle
    nim_client: NimClient

    def _build_customer_context(self, customer: Customer) -> dict[str, Any]:
        wishlist = [
            item.to_context_dict()
            for item in self.repositories.wishlist.list_active_for_customer(customer.phone)
        ]
        return customer.to_context_dict(wishlist)

    def _build_inventory_context(self) -> list[dict[str, Any]]:
        return [product.to_context_dict() for product in self.repositories.products.list_available()]

    def _build_store_context(self) -> dict[str, Any]:
        store_config = self.repositories.store_config.get()
        if store_config is None:
            return {
                "store_name": self.settings.store_name,
                "store_hours": self.settings.store_hours,
                "return_policy": self.settings.return_policy,
                "payment_methods": list(self.settings.payment_methods),
                "delivery_areas": list(self.settings.delivery_areas),
                "promotions": list(self.settings.promotions),
                "currency_label": self.settings.currency_label,
                "support_phone": self.settings.support_phone,
            }
        return store_config.to_context_dict()

    def _build_history_messages(self, phone: str, exclude_message_sid: str | None = None) -> list[ChatMessage]:
        messages = self.repositories.conversations.list_recent(
            phone,
            limit=10,
            exclude_message_sid=exclude_message_sid,
        )
        return [message.to_chat_message() for message in messages]

    def _build_prompt_messages(
        self,
        customer: Customer,
        incoming: IncomingMessage,
    ) -> list[ChatMessage]:
        store_config = self._build_store_context()
        master_prompt = load_master_prompt(
            self.settings.master_prompt_path,
            store_config["store_name"],
        )
        context_block = build_context_block(
            customer_context=self._build_customer_context(customer),
            inventory_context=self._build_inventory_context(),
            store_config=store_config,
            current_date=today_iso(),
        )
        history_messages = self._build_history_messages(
            customer.phone,
            exclude_message_sid=incoming.message_sid,
        )
        return build_chat_messages(
            master_prompt=master_prompt,
            context_block=context_block,
            history=history_messages,
            current_message=incoming.body,
        )

    def _looks_like_escalation(self, text: str) -> bool:
        lowered = text.lower()
        triggers = [
            "refund",
            "wrong item",
            "damaged",
            "broken",
            "human",
            "agent",
            "legal",
            "lawyer",
            "chargeback",
            "threat",
            "abusive",
        ]
        return any(trigger in lowered for trigger in triggers)

    def _format_order_summary(self, order_intent: OrderIntent) -> str:
        if not order_intent.items:
            return "Thanks, I have your order details."
        first_item = order_intent.items[0]
        if len(order_intent.items) == 1:
            item_text = first_item.product_name
            if first_item.size:
                item_text += f" in {first_item.size}"
            if first_item.color:
                item_text += f" / {first_item.color}"
        else:
            item_text = f"{len(order_intent.items)} items"
        total = format_currency(order_intent.total_amount(), self._build_store_context()["currency_label"])
        return f"Perfect - I have {item_text}. Total is {total}."

    def _persist_memory_update(self, customer: Customer, memory_update: MemoryUpdate) -> None:
        payload = memory_update.to_payload()
        self.repositories.memory_updates.create(customer.phone, payload, memory_update.sentiment)
        if memory_update.new_preferences:
            self.repositories.customers.update_preferences(customer.phone, memory_update.new_preferences)
        for product_id in memory_update.wishlist_add:
            product = self.repositories.products.get(product_id)
            self.repositories.wishlist.upsert(
                customer.phone,
                product_id,
                product.name if product else product_id,
            )
        for product_id in memory_update.wishlist_remove:
            self.repositories.wishlist.deactivate(customer.phone, product_id)

    def _persist_order_intent(self, customer: Customer, order_intent: OrderIntent) -> int:
        order_id = self.repositories.order_intents.create(order_intent)
        total = order_intent.total_amount()
        summary_products = ", ".join(
            item.product_name for item in order_intent.items if item.product_name
        )
        if not summary_products:
            summary_products = "Order"
        self.repositories.customers.append_purchase_history(
            customer.phone,
            {
                "product": summary_products,
                "date": today_iso(),
                "amount": total,
                "status": "pending",
            },
            order_increment=1,
            amount_increment=total,
        )
        return order_id

    def _create_escalation(
        self,
        customer: Customer,
        reason: str,
        payload: dict[str, Any],
    ) -> int:
        return self.repositories.escalations.create(customer.phone, reason, payload)

    async def handle_incoming(self, incoming: IncomingMessage) -> BotResult:
        existing = self.repositories.conversations.get_by_message_sid(incoming.message_sid)
        if existing is not None:
            metadata = existing.metadata
            response_text = metadata.get("response_text")
            if not response_text:
                response_text = "Thanks - I received your message and I am checking it now."
            response_xml = metadata.get("response_xml") or render_twiml_message(response_text)
            parsed = ParsedAssistantResponse(
                visible_text=response_text,
                memory_update=None,
                order_intent=None,
                escalate=bool(metadata.get("status") == "escalated"),
                raw_text=str(metadata.get("raw_response") or response_text),
            )
            return BotResult(
                visible_text=response_text,
                twiml_xml=response_xml,
                parsed=parsed,
                duplicate=True,
                escalated=parsed.escalate,
                response_record_id=existing.id,
            )

        inbound_record, created = self.repositories.conversations.insert_inbound(
            incoming.phone,
            incoming.message_sid,
            incoming.body,
            metadata={
                "profile_name": incoming.profile_name,
                "request_payload": incoming.raw_payload,
            },
        )
        if not created:
            metadata = inbound_record.metadata
            response_text = metadata.get("response_text")
            if not response_text:
                response_text = "Thanks - I received your message and I am checking it now."
            response_xml = metadata.get("response_xml") or render_twiml_message(response_text)
            parsed = ParsedAssistantResponse(
                visible_text=response_text,
                memory_update=None,
                order_intent=None,
                escalate=False,
                raw_text=str(metadata.get("raw_response") or response_text),
            )
            return BotResult(
                visible_text=response_text,
                twiml_xml=response_xml,
                parsed=parsed,
                duplicate=True,
                escalated=False,
                response_record_id=inbound_record.id,
            )

        customer = self.repositories.customers.get_or_create(
            incoming.phone,
            incoming.profile_name,
        )
        prompt_messages = self._build_prompt_messages(customer, incoming)

        try:
            raw_response = await self.nim_client.generate(prompt_messages)
        except NimClientError as exc:
            fallback_text = ESCALATION_MESSAGE
            parsed = ParsedAssistantResponse(
                visible_text=fallback_text,
                memory_update=None,
                order_intent=None,
                escalate=True,
                raw_text=str(exc),
            )
            response_xml = render_twiml_message(fallback_text)
            self.repositories.conversations.update_inbound_response(
                incoming.message_sid,
                fallback_text,
                response_xml,
                {
                    "raw_response": str(exc),
                    "status": "escalated",
                    "parse_mode": "fallback",
                },
                status="escalated",
            )
            self._create_escalation(
                customer,
                "generation_error",
                {
                    "incoming": incoming.raw_payload,
                    "error": str(exc),
                },
            )
            self.repositories.conversations.insert_outbound(
                incoming.phone,
                fallback_text,
                metadata={"source": "fallback", "reason": "generation_error"},
            )
            self.repositories.customers.touch(incoming.phone, mark_returning=True)
            return BotResult(
                visible_text=fallback_text,
                twiml_xml=response_xml,
                parsed=parsed,
                duplicate=False,
                escalated=True,
            )

        parsed = parse_assistant_response(raw_response)
        forced_escalation = self._looks_like_escalation(incoming.body)
        escalated = parsed.escalate or forced_escalation
        visible_text = parsed.visible_text or "I am here to help - what are you looking for today?"
        if escalated:
            visible_text = ESCALATION_MESSAGE

        if parsed.memory_update is not None:
            memory_update = parsed.memory_update
            if not memory_update.customer_phone:
                memory_update.customer_phone = incoming.phone
            self._persist_memory_update(customer, memory_update)

        if parsed.order_intent is not None:
            order_intent = parsed.order_intent
            if not order_intent.customer_phone:
                order_intent.customer_phone = incoming.phone
            self._persist_order_intent(customer, order_intent)
            if not visible_text:
                visible_text = self._format_order_summary(order_intent)

        if escalated:
            self._create_escalation(
                customer,
                "assistant_escalated" if parsed.escalate else "keyword_escalated",
                {
                    "incoming": incoming.raw_payload,
                    "raw_response": raw_response,
                    "parsed": {
                        "visible_text": parsed.visible_text,
                        "escalate": parsed.escalate,
                    },
                },
            )

        response_xml = render_twiml_message(visible_text)
        self.repositories.conversations.update_inbound_response(
            incoming.message_sid,
            visible_text,
            response_xml,
            {
                "raw_response": raw_response,
                "parsed": {
                    "visible_text": parsed.visible_text,
                    "escalate": parsed.escalate,
                    "has_memory_update": parsed.memory_update is not None,
                    "has_order_intent": parsed.order_intent is not None,
                    "forced_escalation": forced_escalation,
                },
                "status": "escalated" if escalated else "ok",
            },
            status="escalated" if escalated else "done",
        )
        self.repositories.conversations.insert_outbound(
            incoming.phone,
            visible_text,
            metadata={
                "source": "assistant",
                "parsed": {
                    "has_memory_update": parsed.memory_update is not None,
                    "has_order_intent": parsed.order_intent is not None,
                    "escalated": escalated,
                },
            },
        )
        self.repositories.customers.touch(incoming.phone, mark_returning=True)

        return BotResult(
            visible_text=visible_text,
            twiml_xml=response_xml,
            parsed=parsed,
            duplicate=False,
            escalated=escalated,
        )
