import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


async def _post_n8n_webhook(url: str, payload: dict[str, Any], label: str) -> bool:
    settings = get_settings()
    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Secret": settings.webhook_secret,
    }
    try:
        async with httpx.AsyncClient(timeout=settings.n8n_timeout_seconds) as client:
            response = await client.post(url, json=payload, headers=headers)
            if 200 <= response.status_code < 300:
                return True
            logger.warning(
                "n8n %s webhook returned non-2xx status=%s",
                label,
                response.status_code,
            )
            return False
    except httpx.HTTPError as exc:
        logger.warning(
            "n8n %s webhook unreachable: %s",
            label,
            type(exc).__name__,
        )
        return False


async def trigger_n8n_lead_intake(payload: dict[str, Any]) -> bool:
    """
    Dispatch a lead intake event to n8n asynchronously.

    Returns True if n8n acknowledged the webhook, False otherwise.
    Never raises so lead submission remains resilient when n8n is offline.
    """
    settings = get_settings()
    return await _post_n8n_webhook(settings.n8n_webhook_url, payload, "lead-intake")


async def trigger_n8n_approved_email_send(payload: dict[str, Any]) -> bool:
    """
    Dispatch an approved email event to n8n for delivery.

    Returns True if n8n acknowledged the webhook, False otherwise.
    """
    settings = get_settings()
    return await _post_n8n_webhook(
        settings.n8n_send_email_webhook_url, payload, "send-approved-email"
    )
