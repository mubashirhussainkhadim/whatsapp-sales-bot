from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping
import json
import sqlite3

from .db import SQLiteDatabase
from .models import (
    ChatMessage,
    ConversationMessage,
    Customer,
    EscalationRecord,
    OrderIntent,
    Product,
    StoreConfig,
    WishlistItem,
)
from .utils import (
    ensure_str_list,
    json_dumps,
    merge_unique_strings,
    safe_json_loads,
    utc_now_iso,
)


def _product_from_row(row: sqlite3.Row) -> Product:
    return Product(
        id=row["id"],
        name=row["name"],
        category=row["category"],
        price=int(row["price"]),
        sizes=ensure_str_list(safe_json_loads(row["sizes_json"], [])),
        colors=ensure_str_list(safe_json_loads(row["colors_json"], [])),
        stock_qty=int(row["stock_qty"]),
        description=row["description"],
        tags=ensure_str_list(safe_json_loads(row["tags_json"], [])),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _customer_from_row(row: sqlite3.Row) -> Customer:
    return Customer(
        id=int(row["id"]),
        phone=row["phone"],
        name=row["name"],
        is_new=bool(row["is_new"]),
        last_seen=row["last_seen"],
        total_orders=int(row["total_orders"]),
        total_spent=int(row["total_spent"]),
        preferences=ensure_str_list(safe_json_loads(row["preferences_json"], [])),
        purchase_history=safe_json_loads(row["purchase_history_json"], []),
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _store_config_from_row(row: sqlite3.Row) -> StoreConfig:
    return StoreConfig(
        id=int(row["id"]),
        store_name=row["store_name"],
        store_hours=row["store_hours"],
        return_policy=row["return_policy"],
        payment_methods=ensure_str_list(safe_json_loads(row["payment_methods_json"], [])),
        delivery_areas=ensure_str_list(safe_json_loads(row["delivery_areas_json"], [])),
        promotions=ensure_str_list(safe_json_loads(row["promotions_json"], [])),
        currency_label=row["currency_label"],
        support_phone=row["support_phone"] or "",
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _wishlist_from_row(row: sqlite3.Row) -> WishlistItem:
    return WishlistItem(
        id=int(row["id"]),
        customer_phone=row["customer_phone"],
        product_id=row["product_id"],
        product_name=row["product_name"],
        notes=row["notes"],
        active=bool(row["active"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _conversation_from_row(row: sqlite3.Row) -> ConversationMessage:
    return ConversationMessage(
        id=int(row["id"]),
        customer_phone=row["customer_phone"],
        direction=row["direction"],
        message_sid=row["message_sid"],
        body=row["body"],
        status=row["status"],
        metadata=safe_json_loads(row["metadata_json"], {}),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _escalation_from_row(row: sqlite3.Row) -> EscalationRecord:
    return EscalationRecord(
        id=int(row["id"]),
        customer_phone=row["customer_phone"],
        reason=row["reason"],
        payload=safe_json_loads(row["payload_json"], {}),
        status=row["status"],
        created_at=row["created_at"],
        resolved_at=row["resolved_at"],
    )


class ProductRepository:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def count(self) -> int:
        row = self.db.fetch_one("SELECT COUNT(*) AS count FROM products")
        return int(row["count"]) if row else 0

    def list_all(self) -> list[Product]:
        rows = self.db.fetch_all("SELECT * FROM products ORDER BY category, name")
        return [_product_from_row(row) for row in rows]

    def list_available(self) -> list[Product]:
        rows = self.db.fetch_all(
            "SELECT * FROM products WHERE stock_qty > 0 ORDER BY category, name"
        )
        return [_product_from_row(row) for row in rows]

    def get(self, product_id: str) -> Product | None:
        row = self.db.fetch_one("SELECT * FROM products WHERE id = ?", (product_id,))
        return _product_from_row(row) if row else None

    def create_or_update(self, product: Product) -> None:
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO products (
                id, name, category, price, sizes_json, colors_json, stock_qty,
                description, tags_json, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                category = excluded.category,
                price = excluded.price,
                sizes_json = excluded.sizes_json,
                colors_json = excluded.colors_json,
                stock_qty = excluded.stock_qty,
                description = excluded.description,
                tags_json = excluded.tags_json,
                updated_at = excluded.updated_at
            """,
            (
                product.id,
                product.name,
                product.category,
                int(product.price),
                json_dumps(product.sizes),
                json_dumps(product.colors),
                int(product.stock_qty),
                product.description,
                json_dumps(product.tags),
                product.created_at or now,
                now,
            ),
        )

    def delete(self, product_id: str) -> None:
        self.db.execute("DELETE FROM products WHERE id = ?", (product_id,))


class StoreConfigRepository:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def get(self) -> StoreConfig | None:
        row = self.db.fetch_one("SELECT * FROM store_config WHERE id = 1")
        return _store_config_from_row(row) if row else None

    def upsert(self, config: StoreConfig) -> None:
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO store_config (
                id, store_name, store_hours, return_policy,
                payment_methods_json, delivery_areas_json, promotions_json,
                currency_label, support_phone, created_at, updated_at
            )
            VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                store_name = excluded.store_name,
                store_hours = excluded.store_hours,
                return_policy = excluded.return_policy,
                payment_methods_json = excluded.payment_methods_json,
                delivery_areas_json = excluded.delivery_areas_json,
                promotions_json = excluded.promotions_json,
                currency_label = excluded.currency_label,
                support_phone = excluded.support_phone,
                updated_at = excluded.updated_at
            """,
            (
                config.store_name,
                config.store_hours,
                config.return_policy,
                json_dumps(config.payment_methods),
                json_dumps(config.delivery_areas),
                json_dumps(config.promotions),
                config.currency_label,
                config.support_phone,
                config.created_at or now,
                now,
            ),
        )


class CustomerRepository:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def count(self) -> int:
        row = self.db.fetch_one("SELECT COUNT(*) AS count FROM customers")
        return int(row["count"]) if row else 0

    def get(self, phone: str) -> Customer | None:
        row = self.db.fetch_one("SELECT * FROM customers WHERE phone = ?", (phone,))
        return _customer_from_row(row) if row else None

    def list_all(self) -> list[Customer]:
        rows = self.db.fetch_all(
            "SELECT * FROM customers ORDER BY COALESCE(last_seen, created_at) DESC, id DESC"
        )
        return [_customer_from_row(row) for row in rows]

    def create(self, customer: Customer) -> None:
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO customers (
                phone, name, is_new, last_seen, total_orders, total_spent,
                preferences_json, purchase_history_json, notes, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                customer.phone,
                customer.name,
                1 if customer.is_new else 0,
                customer.last_seen,
                customer.total_orders,
                customer.total_spent,
                json_dumps(customer.preferences),
                json_dumps(customer.purchase_history),
                customer.notes,
                customer.created_at or now,
                customer.updated_at or now,
            ),
        )

    def get_or_create(self, phone: str, name: str | None = None) -> Customer:
        customer = self.get(phone)
        if customer is not None:
            if name and not customer.name:
                self.set_name(phone, name)
                customer = self.get(phone) or customer
            return customer

        created = Customer(
            id=0,
            phone=phone,
            name=name,
            is_new=True,
            last_seen=None,
            total_orders=0,
            total_spent=0,
            preferences=[],
            purchase_history=[],
            notes="",
        )
        self.create(created)
        return self.get(phone) or created

    def set_name(self, phone: str, name: str) -> None:
        self.db.execute(
            "UPDATE customers SET name = ?, updated_at = ? WHERE phone = ?",
            (name, utc_now_iso(), phone),
        )

    def touch(self, phone: str, mark_returning: bool = True) -> None:
        self.db.execute(
            """
            UPDATE customers
            SET last_seen = ?, is_new = ?, updated_at = ?
            WHERE phone = ?
            """,
            (
                utc_now_iso(),
                0 if mark_returning else 1,
                utc_now_iso(),
                phone,
            ),
        )

    def update_preferences(self, phone: str, new_preferences: list[str]) -> None:
        customer = self.get(phone)
        if customer is None:
            return
        merged = merge_unique_strings(customer.preferences, new_preferences)
        self.db.execute(
            """
            UPDATE customers
            SET preferences_json = ?, updated_at = ?
            WHERE phone = ?
            """,
            (json_dumps(merged), utc_now_iso(), phone),
        )

    def append_purchase_history(
        self,
        phone: str,
        entry: Mapping[str, Any],
        order_increment: int = 1,
        amount_increment: int = 0,
    ) -> None:
        customer = self.get(phone)
        if customer is None:
            return
        history = list(customer.purchase_history)
        history.append(dict(entry))
        self.db.execute(
            """
            UPDATE customers
            SET purchase_history_json = ?,
                total_orders = total_orders + ?,
                total_spent = total_spent + ?,
                updated_at = ?
            WHERE phone = ?
            """,
            (
                json_dumps(history),
                int(order_increment),
                int(amount_increment),
                utc_now_iso(),
                phone,
            ),
        )

    def update_notes(self, phone: str, notes: str) -> None:
        self.db.execute(
            "UPDATE customers SET notes = ?, updated_at = ? WHERE phone = ?",
            (notes, utc_now_iso(), phone),
        )

    def all_context(self) -> list[Customer]:
        return self.list_all()


class WishlistRepository:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def list_active_for_customer(self, phone: str) -> list[WishlistItem]:
        rows = self.db.fetch_all(
            """
            SELECT * FROM wishlist_items
            WHERE customer_phone = ? AND active = 1
            ORDER BY updated_at DESC, id DESC
            """,
            (phone,),
        )
        return [_wishlist_from_row(row) for row in rows]

    def list_all(self) -> list[WishlistItem]:
        rows = self.db.fetch_all(
            "SELECT * FROM wishlist_items ORDER BY active DESC, updated_at DESC, id DESC"
        )
        return [_wishlist_from_row(row) for row in rows]

    def upsert(self, phone: str, product_id: str, product_name: str, notes: str = "") -> None:
        now = utc_now_iso()
        self.db.execute(
            """
            INSERT INTO wishlist_items (
                customer_phone, product_id, product_name, notes, active, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, 1, ?, ?)
            ON CONFLICT(customer_phone, product_id) DO UPDATE SET
                product_name = excluded.product_name,
                notes = excluded.notes,
                active = 1,
                updated_at = excluded.updated_at
            """,
            (phone, product_id, product_name, notes, now, now),
        )

    def deactivate(self, phone: str, product_id: str) -> None:
        self.db.execute(
            """
            UPDATE wishlist_items
            SET active = 0, updated_at = ?
            WHERE customer_phone = ? AND product_id = ?
            """,
            (utc_now_iso(), phone, product_id),
        )


class MemoryUpdateRepository:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def create(self, phone: str, payload: Mapping[str, Any], sentiment: str) -> None:
        self.db.execute(
            """
            INSERT INTO memory_updates (customer_phone, payload_json, sentiment, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (phone, json_dumps(payload), sentiment, utc_now_iso()),
        )

    def list_all(self) -> list[dict[str, Any]]:
        rows = self.db.fetch_all(
            "SELECT * FROM memory_updates ORDER BY created_at DESC, id DESC"
        )
        parsed: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["payload"] = safe_json_loads(item["payload_json"], {})
            parsed.append(item)
        return parsed

    def list_for_customer(self, phone: str) -> list[dict[str, Any]]:
        rows = self.db.fetch_all(
            """
            SELECT * FROM memory_updates
            WHERE customer_phone = ?
            ORDER BY created_at DESC, id DESC
            """,
            (phone,),
        )
        parsed: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["payload"] = safe_json_loads(item["payload_json"], {})
            parsed.append(item)
        return parsed


class OrderIntentRepository:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def create(self, order_intent: OrderIntent) -> int:
        now = utc_now_iso()
        return self.db.execute(
            """
            INSERT INTO order_intents (customer_phone, payload_json, status, created_at, updated_at)
            VALUES (?, ?, 'pending', ?, ?)
            """,
            (
                order_intent.customer_phone,
                json_dumps(order_intent.to_payload()),
                now,
                now,
            ),
        )

    def list_all(self) -> list[dict[str, Any]]:
        rows = self.db.fetch_all(
            "SELECT * FROM order_intents ORDER BY created_at DESC, id DESC"
        )
        return [dict(row) for row in rows]

    def count_pending(self) -> int:
        row = self.db.fetch_one(
            "SELECT COUNT(*) AS count FROM order_intents WHERE status = 'pending'"
        )
        return int(row["count"]) if row else 0


class EscalationRepository:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def create(self, phone: str, reason: str, payload: Mapping[str, Any]) -> int:
        now = utc_now_iso()
        return self.db.execute(
            """
            INSERT INTO escalations (customer_phone, reason, payload_json, status, created_at)
            VALUES (?, ?, ?, 'open', ?)
            """,
            (phone, reason, json_dumps(payload), now),
        )

    def list_all(self) -> list[EscalationRecord]:
        rows = self.db.fetch_all(
            "SELECT * FROM escalations ORDER BY created_at DESC, id DESC"
        )
        return [_escalation_from_row(row) for row in rows]

    def list_open(self) -> list[EscalationRecord]:
        rows = self.db.fetch_all(
            "SELECT * FROM escalations WHERE status = 'open' ORDER BY created_at DESC, id DESC"
        )
        return [_escalation_from_row(row) for row in rows]

    def count_open(self) -> int:
        row = self.db.fetch_one(
            "SELECT COUNT(*) AS count FROM escalations WHERE status = 'open'"
        )
        return int(row["count"]) if row else 0

    def resolve(self, escalation_id: int) -> None:
        self.db.execute(
            """
            UPDATE escalations
            SET status = 'resolved', resolved_at = ?
            WHERE id = ?
            """,
            (utc_now_iso(), escalation_id),
        )


class ConversationRepository:
    def __init__(self, db: SQLiteDatabase):
        self.db = db

    def get_by_message_sid(self, message_sid: str) -> ConversationMessage | None:
        row = self.db.fetch_one(
            "SELECT * FROM conversations WHERE message_sid = ?",
            (message_sid,),
        )
        return _conversation_from_row(row) if row else None

    def insert_inbound(
        self,
        phone: str,
        message_sid: str,
        body: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> tuple[ConversationMessage, bool]:
        now = utc_now_iso()
        try:
            row_id = self.db.execute(
                """
                INSERT INTO conversations (
                    customer_phone, direction, message_sid, body, status, metadata_json,
                    created_at, updated_at
                )
                VALUES (?, 'in', ?, ?, 'processing', ?, ?, ?)
                """,
                (
                    phone,
                    message_sid,
                    body,
                    json_dumps(metadata or {}),
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            existing = self.get_by_message_sid(message_sid)
            if existing is not None:
                return existing, False
            raise
        row = self.db.fetch_one("SELECT * FROM conversations WHERE id = ?", (row_id,))
        assert row is not None
        return _conversation_from_row(row), True

    def update_inbound_response(
        self,
        message_sid: str,
        response_text: str,
        response_xml: str,
        parsed_payload: Mapping[str, Any],
        status: str = "done",
    ) -> None:
        existing = self.get_by_message_sid(message_sid)
        if existing is None:
            return
        metadata = dict(existing.metadata)
        metadata.update(
            {
                "response_text": response_text,
                "response_xml": response_xml,
                "parsed_payload": dict(parsed_payload),
                "status": status,
            }
        )
        self.db.execute(
            """
            UPDATE conversations
            SET status = ?, metadata_json = ?, updated_at = ?
            WHERE message_sid = ?
            """,
            (status, json_dumps(metadata), utc_now_iso(), message_sid),
        )

    def insert_outbound(
        self,
        phone: str,
        body: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> ConversationMessage:
        now = utc_now_iso()
        row_id = self.db.execute(
            """
            INSERT INTO conversations (
                customer_phone, direction, message_sid, body, status, metadata_json,
                created_at, updated_at
            )
            VALUES (?, 'out', NULL, ?, 'sent', ?, ?, ?)
            """,
            (
                phone,
                body,
                json_dumps(metadata or {}),
                now,
                now,
            ),
        )
        row = self.db.fetch_one("SELECT * FROM conversations WHERE id = ?", (row_id,))
        assert row is not None
        return _conversation_from_row(row)

    def list_recent(
        self,
        phone: str,
        limit: int = 10,
        exclude_message_sid: str | None = None,
    ) -> list[ConversationMessage]:
        if exclude_message_sid:
            rows = self.db.fetch_all(
                """
                SELECT * FROM conversations
                WHERE customer_phone = ? AND (message_sid IS NULL OR message_sid != ?)
                ORDER BY id DESC
                LIMIT ?
                """,
                (phone, exclude_message_sid, limit),
            )
        else:
            rows = self.db.fetch_all(
                """
                SELECT * FROM conversations
                WHERE customer_phone = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (phone, limit),
            )
        messages = [_conversation_from_row(row) for row in rows]
        messages.reverse()
        return messages

    def list_all(self) -> list[ConversationMessage]:
        rows = self.db.fetch_all("SELECT * FROM conversations ORDER BY id DESC")
        return [_conversation_from_row(row) for row in rows]


@dataclass(slots=True)
class RepositoryBundle:
    customers: CustomerRepository
    products: ProductRepository
    store_config: StoreConfigRepository
    conversations: ConversationRepository
    wishlist: WishlistRepository
    memory_updates: MemoryUpdateRepository
    order_intents: OrderIntentRepository
    escalations: EscalationRepository


def build_repositories(db: SQLiteDatabase) -> RepositoryBundle:
    return RepositoryBundle(
        customers=CustomerRepository(db),
        products=ProductRepository(db),
        store_config=StoreConfigRepository(db),
        conversations=ConversationRepository(db),
        wishlist=WishlistRepository(db),
        memory_updates=MemoryUpdateRepository(db),
        order_intents=OrderIntentRepository(db),
        escalations=EscalationRepository(db),
    )
