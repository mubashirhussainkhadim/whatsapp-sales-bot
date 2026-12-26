from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT_DIR / "data" / "bot.sqlite3"
DEFAULT_PROMPT_PATH = ROOT_DIR / "MASTER_PROMPT.txt"


def _split_env_list(value: str | None, default: list[str]) -> list[str]:
    if not value:
        return list(default)
    items = [item.strip() for item in value.replace("\n", ",").split(",")]
    return [item for item in items if item]


@dataclass(slots=True)
class Settings:
    app_name: str
    store_name: str
    store_hours: str
    return_policy: str
    payment_methods: list[str]
    delivery_areas: list[str]
    promotions: list[str]
    currency_label: str
    support_phone: str
    db_path: Path
    master_prompt_path: Path
    twilio_auth_token: str
    nim_api_url: str
    nim_api_key: str
    nim_model: str
    nim_timeout_seconds: float
    admin_title: str

    @classmethod
    def from_env(cls) -> "Settings":
        db_path = Path(os.getenv("DB_PATH", str(DEFAULT_DB_PATH))).expanduser()
        return cls(
            app_name=os.getenv("APP_NAME", "WhatsApp Sales Bot"),
            store_name=os.getenv("STORE_NAME", "StyleHub"),
            store_hours=os.getenv("STORE_HOURS", "Mon-Sat 10:00 AM - 9:00 PM"),
            return_policy=os.getenv(
                "RETURN_POLICY",
                "Exchange within 7 days on unused items with receipt.",
            ),
            payment_methods=_split_env_list(
                os.getenv("PAYMENT_METHODS"),
                ["COD", "Bank Transfer", "JazzCash"],
            ),
            delivery_areas=_split_env_list(
                os.getenv("DELIVERY_AREAS"),
                ["Karachi", "Lahore", "Islamabad"],
            ),
            promotions=_split_env_list(
                os.getenv("PROMOTIONS"),
                ["EID15 - 15% off select clothing"],
            ),
            currency_label=os.getenv("CURRENCY_LABEL", "Rs."),
            support_phone=os.getenv("SUPPORT_PHONE", "+92 300 1234567"),
            db_path=db_path,
            master_prompt_path=Path(
                os.getenv("MASTER_PROMPT_PATH", str(DEFAULT_PROMPT_PATH))
            ).expanduser(),
            twilio_auth_token=os.getenv("TWILIO_AUTH_TOKEN", ""),
            nim_api_url=os.getenv(
                "NIM_API_URL",
                "https://api.nim.nvidia.com/v1/chat/completions",
            ),
            nim_api_key=os.getenv("NIM_API_KEY", ""),
            nim_model=os.getenv("NIM_MODEL", "meta/llama-3.1-70b-instruct"),
            nim_timeout_seconds=float(os.getenv("NIM_TIMEOUT_SECONDS", "30")),
            admin_title=os.getenv("ADMIN_TITLE", "Sales Bot Admin"),
        )

