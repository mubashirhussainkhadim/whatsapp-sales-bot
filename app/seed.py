from __future__ import annotations

from .config import Settings
from .models import Customer, Product, StoreConfig
from .repositories import RepositoryBundle


def seed_database(repositories: RepositoryBundle, settings: Settings) -> None:
    if repositories.store_config.get() is None:
        repositories.store_config.upsert(
            StoreConfig(
                id=1,
                store_name=settings.store_name,
                store_hours=settings.store_hours,
                return_policy=settings.return_policy,
                payment_methods=list(settings.payment_methods),
                delivery_areas=list(settings.delivery_areas),
                promotions=list(settings.promotions),
                currency_label=settings.currency_label,
                support_phone=settings.support_phone,
            )
        )

    if repositories.products.count() == 0:
        seed_products = [
            Product(
                id="CL-1001",
                name="Linen Summer Shirt",
                category="clothing",
                price=2800,
                sizes=["S", "M", "L"],
                colors=["off-white", "powder blue", "sage green"],
                stock_qty=8,
                description="Lightweight linen blend shirt that stays breathable in warm weather.",
                tags=["summer", "linen", "formal", "bestseller"],
            ),
            Product(
                id="CL-1002",
                name="Comfort Polo",
                category="clothing",
                price=1800,
                sizes=["M", "L", "XL"],
                colors=["navy", "black", "white"],
                stock_qty=5,
                description="Cotton-blend polo with a clean fit for everyday wear.",
                tags=["cotton", "casual", "budget"],
            ),
            Product(
                id="EL-2001",
                name="X1 Portable Speaker",
                category="electronics",
                price=4500,
                sizes=[],
                colors=["black"],
                stock_qty=4,
                description="12-hour battery with IPX5 splash resistance.",
                tags=["audio", "portable", "bestseller"],
            ),
            Product(
                id="EL-2002",
                name="Wireless Earbuds 3",
                category="electronics",
                price=5200,
                sizes=[],
                colors=["white"],
                stock_qty=10,
                description="Noise isolation with a compact charging case.",
                tags=["audio", "wireless"],
            ),
            Product(
                id="EL-2003",
                name="Smartwatch Lite",
                category="electronics",
                price=6900,
                sizes=[],
                colors=["midnight"],
                stock_qty=0,
                description="Lightweight smartwatch with fitness and notifications.",
                tags=["wearable", "smartwatch"],
            ),
        ]
        for product in seed_products:
            repositories.products.create_or_update(product)

    if repositories.customers.count() == 0:
        repositories.customers.create(
            Customer(
                id=0,
                phone="+923001234567",
                name="Sara",
                is_new=False,
                last_seen="2026-05-20T12:00:00+00:00",
                total_orders=2,
                total_spent=7000,
                preferences=["budget_under_5000", "electronics"],
                purchase_history=[
                    {
                        "product": "Wireless Earbuds 3",
                        "date": "2026-05-01",
                        "amount": 5200,
                        "status": "completed",
                    },
                    {
                        "product": "Comfort Polo",
                        "date": "2026-04-12",
                        "amount": 1800,
                        "status": "completed",
                    },
                ],
                notes="Prefers practical electronics.",
            )
        )

    if not repositories.wishlist.list_active_for_customer("+923001234567"):
        repositories.wishlist.upsert(
            "+923001234567",
            "EL-2001",
            "X1 Portable Speaker",
            "Asked about it previously.",
        )

