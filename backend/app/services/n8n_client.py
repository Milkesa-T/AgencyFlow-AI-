import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


async def trigger_n8n_lead_intake(payload: dict[str, Any]) -> bool:
    """
    Dispatch a lead intake event to n8n asynchronously.

    Returns True if n8n acknowledged the webhook, False otherwise.
    Never raises so lead submission remains resilient when n8n is offline.
    """
    settings = get_settings()
    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Secret": settings.webhook_secret,
    }
    try:
        async with httpx.AsyncClient(timeout=settings.n8n_timeout_seconds) as client:
            response = await client.post(
                settings.n8n_webhook_url,
                json=payload,
                headers=headers,
            )
            if 200 <= response.status_code < 300:
                return True
            logger.warning(
                "n8n webhook returned non-2xx status=%s for lead_id=%s",
                response.status_code,
                payload.get("lead_id"),
            )
            return False
    except httpx.HTTPError as exc:
        logger.warning(
            "n8n webhook unreachable for lead_id=%s: %s",
            payload.get("lead_id"),
            type(exc).__name__,
        )
        return False
