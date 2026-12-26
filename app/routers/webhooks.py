from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from ..dependencies import get_bot_service
from ..models import IncomingMessage
from ..services.bot import BotService
from ..services.security import verify_twilio_signature
from ..utils import read_request_payload, render_twiml_message


router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/twilio")
async def twilio_webhook(
    request: Request,
    bot_service: BotService = Depends(get_bot_service),
) -> Response:
    payload = await read_request_payload(request)
    settings = request.app.state.settings
    signature = request.headers.get("X-Twilio-Signature") or request.headers.get(
        "x-twilio-signature"
    )
    if settings.twilio_auth_token and not verify_twilio_signature(
        str(request.url),
        payload,
        signature,
        settings.twilio_auth_token,
    ):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    phone = payload.get("From", "").strip()
    body = payload.get("Body", "").strip()
    message_sid = (
        payload.get("MessageSid")
        or payload.get("SmsSid")
        or payload.get("message_sid")
        or ""
    ).strip()

    if not phone or not message_sid:
        return Response(
            content=render_twiml_message("I am here to help - what are you looking for today?"),
            media_type="application/xml",
        )

    incoming = IncomingMessage(
        phone=phone,
        profile_name=payload.get("ProfileName") or payload.get("WaId"),
        body=body,
        message_sid=message_sid,
        raw_payload=payload,
    )
    result = await bot_service.handle_incoming(incoming)
    return Response(content=result.twiml_xml, media_type="application/xml")

