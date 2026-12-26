from __future__ import annotations


def test_admin_crud_smoke(client, app) -> None:
    response = client.get("/admin")
    assert response.status_code == 200
    assert "Dashboard" in response.text

    product_payload = {
        "id": "EL-2999",
        "name": "Test Speaker",
        "category": "electronics",
        "price": "3999",
        "sizes": "",
        "colors": "black",
        "stock_qty": "6",
        "description": "A compact test speaker.",
        "tags": "audio, portable",
    }
    create = client.post("/admin/products/new", data=product_payload)
    assert create.status_code in (200, 303)

    products = client.get("/admin/products")
    assert products.status_code == 200
    assert "Test Speaker" in products.text
    assert "EL-2999" in products.text

    store_update = {
        "store_name": "StyleHub Prime",
        "store_hours": "Daily 10:00 AM - 10:00 PM",
        "return_policy": "Exchange within 5 days.",
        "payment_methods": "COD\nBank Transfer",
        "delivery_areas": "Karachi\nLahore",
        "promotions": "SUMMER10",
        "currency_label": "Rs.",
        "support_phone": "+92 300 5555555",
    }
    config = client.post("/admin/store-config", data=store_update)
    assert config.status_code in (200, 303)

    store_page = client.get("/admin/store-config")
    assert store_page.status_code == 200
    assert "StyleHub Prime" in store_page.text

