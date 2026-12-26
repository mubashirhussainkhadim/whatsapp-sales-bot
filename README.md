# WhatsApp Sales Bot

This project implements the WhatsApp sales bot described in `MASTER_PROMPT.txt`.

## What it includes

- FastAPI webhook for Twilio WhatsApp
- NVIDIA NIM chat client
- SQLite persistence with migrations and seed data
- Server-rendered admin console for products, customers, orders, escalations, and store settings
- Hidden-block parsing for `MEMORY_UPDATE`, `ORDER_INTENT`, and `ESCALATE`

## Setup

```bash
python3 -m pip install -e '.[dev]'
```

## Run

```bash
python3 -m uvicorn app.main:app --reload
```

Open:

- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/admin`

## Environment

Optional environment variables:

- `DB_PATH`
- `MASTER_PROMPT_PATH`
- `STORE_NAME`
- `STORE_HOURS`
- `RETURN_POLICY`
- `PAYMENT_METHODS`
- `DELIVERY_AREAS`
- `PROMOTIONS`
- `CURRENCY_LABEL`
- `SUPPORT_PHONE`
- `TWILIO_AUTH_TOKEN`
- `NIM_API_URL`
- `NIM_API_KEY`
- `NIM_MODEL`
- `NIM_TIMEOUT_SECONDS`
- `APP_NAME`
- `ADMIN_TITLE`

If `TWILIO_AUTH_TOKEN` is not set, request signature verification is skipped for local development.

## Tests

```bash
pytest
```

