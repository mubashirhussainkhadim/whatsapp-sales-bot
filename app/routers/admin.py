from __future__ import annotations

from pathlib import Path
from typing import Any
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from ..config import ROOT_DIR
from ..dependencies import get_bot_service, get_repositories
from ..models import Customer, Product, StoreConfig
from ..repositories import RepositoryBundle
from ..services.bot import BotService
from ..utils import format_currency, json_dumps, read_request_payload, split_text_list


router = APIRouter(prefix="/admin", tags=["admin"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


def _render(request: Request, template: str, context: dict[str, Any]) -> HTMLResponse:
    base_context = {
        "request": request,
        "settings": request.app.state.settings,
        "format_currency": format_currency,
        "json_dumps": json_dumps,
    }
    base_context.update(context)
    rendered = templates.get_template(template).render(base_context)
    return HTMLResponse(rendered)


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url=url, status_code=303)


def _product_form_values(product: Product | None) -> dict[str, Any]:
    if product is None:
        return {
            "id": "",
            "name": "",
            "category": "clothing",
            "price": 0,
            "sizes": "",
            "colors": "",
            "stock_qty": 0,
            "description": "",
            "tags": "",
        }
    return {
        "id": product.id,
        "name": product.name,
        "category": product.category,
        "price": product.price,
        "sizes": ", ".join(product.sizes),
        "colors": ", ".join(product.colors),
        "stock_qty": product.stock_qty,
        "description": product.description,
        "tags": ", ".join(product.tags),
    }


@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    db = request.app.state.database
    stats = {
        "customers": repositories.customers.count(),
        "products": repositories.products.count(),
        "available_products": len(repositories.products.list_available()),
        "pending_orders": repositories.order_intents.count_pending(),
        "open_escalations": repositories.escalations.count_open(),
        "memory_updates": db.fetch_one("SELECT COUNT(*) AS count FROM memory_updates")[
            "count"
        ],
    }
    recent_orders = repositories.order_intents.list_all()[:5]
    recent_escalations = repositories.escalations.list_open()[:5]
    return _render(
        request,
        "dashboard.html",
        {
            "title": "Dashboard",
            "stats": stats,
            "recent_orders": recent_orders,
            "recent_escalations": recent_escalations,
        },
    )


@router.get("/products", response_class=HTMLResponse)
def products_index(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    products = repositories.products.list_all()
    return _render(
        request,
        "products.html",
        {
            "title": "Products",
            "products": products,
            "currency_label": request.app.state.settings.currency_label,
        },
    )


@router.get("/products/new", response_class=HTMLResponse)
def product_new(request: Request) -> HTMLResponse:
    return _render(
        request,
        "product_form.html",
        {
            "title": "New Product",
            "product": _product_form_values(None),
            "mode": "create",
        },
    )


@router.post("/products/new")
async def product_create(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> RedirectResponse:
    form = await read_request_payload(request)
    product_id = form.get("id", "").strip()
    if not product_id:
        raise HTTPException(status_code=400, detail="Product ID is required")
    product = Product(
        id=product_id,
        name=form.get("name", "").strip(),
        category=form.get("category", "clothing").strip(),
        price=int(form.get("price", "0") or 0),
        sizes=split_text_list(form.get("sizes")),
        colors=split_text_list(form.get("colors")),
        stock_qty=int(form.get("stock_qty", "0") or 0),
        description=form.get("description", "").strip(),
        tags=split_text_list(form.get("tags")),
    )
    repositories.products.create_or_update(product)
    return _redirect("/admin/products")


@router.get("/products/{product_id}/edit", response_class=HTMLResponse)
def product_edit(
    request: Request,
    product_id: str,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    product = repositories.products.get(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return _render(
        request,
        "product_form.html",
        {
            "title": f"Edit {product.name}",
            "product": _product_form_values(product),
            "mode": "edit",
        },
    )


@router.post("/products/{product_id}/edit")
async def product_update(
    request: Request,
    product_id: str,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> RedirectResponse:
    form = await read_request_payload(request)
    existing = repositories.products.get(product_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Product not found")
    product = Product(
        id=product_id,
        name=form.get("name", "").strip(),
        category=form.get("category", "clothing").strip(),
        price=int(form.get("price", "0") or 0),
        sizes=split_text_list(form.get("sizes")),
        colors=split_text_list(form.get("colors")),
        stock_qty=int(form.get("stock_qty", "0") or 0),
        description=form.get("description", "").strip(),
        tags=split_text_list(form.get("tags")),
        created_at=existing.created_at,
    )
    repositories.products.create_or_update(product)
    return _redirect("/admin/products")


@router.post("/products/{product_id}/delete")
def product_delete(
    product_id: str,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> RedirectResponse:
    repositories.products.delete(product_id)
    return _redirect("/admin/products")


@router.get("/store-config", response_class=HTMLResponse)
def store_config_page(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    store = repositories.store_config.get()
    if store is None:
        store = StoreConfig(
            id=1,
            store_name=request.app.state.settings.store_name,
            store_hours=request.app.state.settings.store_hours,
            return_policy=request.app.state.settings.return_policy,
            payment_methods=list(request.app.state.settings.payment_methods),
            delivery_areas=list(request.app.state.settings.delivery_areas),
            promotions=list(request.app.state.settings.promotions),
            currency_label=request.app.state.settings.currency_label,
            support_phone=request.app.state.settings.support_phone,
        )
    return _render(
        request,
        "store_config.html",
        {
            "title": "Store Config",
            "store": {
                "store_name": store.store_name,
                "store_hours": store.store_hours,
                "return_policy": store.return_policy,
                "payment_methods": "\n".join(store.payment_methods),
                "delivery_areas": "\n".join(store.delivery_areas),
                "promotions": "\n".join(store.promotions),
                "currency_label": store.currency_label,
                "support_phone": store.support_phone,
            },
        },
    )


@router.post("/store-config")
async def store_config_update(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> RedirectResponse:
    form = await read_request_payload(request)
    repositories.store_config.upsert(
        StoreConfig(
            id=1,
            store_name=form.get("store_name", "").strip(),
            store_hours=form.get("store_hours", "").strip(),
            return_policy=form.get("return_policy", "").strip(),
            payment_methods=split_text_list(form.get("payment_methods")),
            delivery_areas=split_text_list(form.get("delivery_areas")),
            promotions=split_text_list(form.get("promotions")),
            currency_label=form.get("currency_label", "Rs.").strip() or "Rs.",
            support_phone=form.get("support_phone", "").strip(),
        )
    )
    return _redirect("/admin/store-config")


@router.get("/customers", response_class=HTMLResponse)
def customers_index(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    return _render(
        request,
        "customers.html",
        {
            "title": "Customers",
            "customers": repositories.customers.list_all(),
            "currency_label": request.app.state.settings.currency_label,
        },
    )


@router.get("/customers/{phone}", response_class=HTMLResponse)
def customer_detail(
    request: Request,
    phone: str,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    customer = repositories.customers.get(phone)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    wishlist = [
        item.to_context_dict()
        for item in repositories.wishlist.list_active_for_customer(phone)
    ]
    conversations = [
        conversation
        for conversation in repositories.conversations.list_all()
        if conversation.customer_phone == phone
    ]
    memory_updates = repositories.memory_updates.list_for_customer(phone)
    return _render(
        request,
        "customer_detail.html",
        {
            "title": customer.name or phone,
            "customer": customer,
            "wishlist": wishlist,
            "conversations": conversations,
            "memory_updates": memory_updates,
        },
    )


@router.post("/customers/{phone}/notes")
async def customer_notes_update(
    request: Request,
    phone: str,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> RedirectResponse:
    form = await read_request_payload(request)
    customer = repositories.customers.get(phone)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    repositories.customers.update_notes(phone, form.get("notes", "").strip())
    return _redirect(f"/admin/customers/{phone}")


@router.get("/orders", response_class=HTMLResponse)
def orders_index(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    orders = repositories.order_intents.list_all()
    parsed_orders = []
    for order in orders:
        payload = json.loads(order["payload_json"])
        parsed_orders.append(
            {
                "id": order["id"],
                "customer_phone": order["customer_phone"],
                "status": order["status"],
                "created_at": order["created_at"],
                "payload": payload,
            }
        )
    return _render(
        request,
        "orders.html",
        {
            "title": "Orders",
            "orders": parsed_orders,
            "currency_label": request.app.state.settings.currency_label,
        },
    )


@router.get("/escalations", response_class=HTMLResponse)
def escalations_index(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    return _render(
        request,
        "escalations.html",
        {
            "title": "Escalations",
            "escalations": repositories.escalations.list_all(),
        },
    )


@router.post("/escalations/{escalation_id}/resolve")
def escalation_resolve(
    escalation_id: int,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> RedirectResponse:
    repositories.escalations.resolve(escalation_id)
    return _redirect("/admin/escalations")


@router.get("/memory-updates", response_class=HTMLResponse)
def memory_updates_index(
    request: Request,
    repositories: RepositoryBundle = Depends(get_repositories),
) -> HTMLResponse:
    updates = repositories.memory_updates.list_all()
    return _render(
        request,
        "memory_updates.html",
        {
            "title": "Memory Updates",
            "updates": updates,
        },
    )
