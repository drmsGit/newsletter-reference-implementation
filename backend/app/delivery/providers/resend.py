"""Resend outbound adapter — one worked example of a real ESP behind the
`DeliveryProvider` contract (ADR-100/101), proving the "no vendor lock-in" claim.

Credentials come from the environment, never code or the DB:
  RESEND_API_KEY   your Resend API key (re_...)          [required to send]
  RESEND_FROM      verified sender, e.g. "News <news@yourdomain.com>"
                   (defaults to Resend's onboarding@resend.dev sandbox sender,
                    which only delivers to your own account email until your
                    domain's DNS is verified)

The adapter builds the request and maps the response to a SendResult; it never
raises for a send failure (network error, unverified domain, bad key) — it
returns success=False with the provider's message, so the send loop records an
accurate "failed" status instead of crashing (ADR-086 spirit, Delivery Q6).
"""
import logging
import os

import httpx

from app.delivery.providers.base import DeliveryProvider, SendResult
from app.rendering.renderers.base import RenderedArtifact

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
DEFAULT_FROM = "onboarding@resend.dev"


class ResendProvider(DeliveryProvider):

    #: Email only, declared rather than discovered. Resend delivers mail; a
    #: push handed to it would fail at the vendor with a message about a
    #: malformed request, which is a bad way to learn about a configuration
    #: mistake. The factory refuses it up front instead (ADR-101).
    channels = frozenset({"email"})
    # Its click event reports the clicked URL, and a tracked link names its
    # content there (task-240).
    click_content_attribution = True

    def __init__(self, api_key: str | None = None, from_address: str | None = None):
        self.api_key = api_key if api_key is not None else os.environ.get("RESEND_API_KEY")
        self.from_address = from_address or os.environ.get("RESEND_FROM", DEFAULT_FROM)

    def send(self, address: dict, artifact: RenderedArtifact) -> SendResult:
        if not self.api_key:
            return SendResult(success=False, message="RESEND_API_KEY is not set")

        # The stored address value (ADR-205 point 3); an email row is
        # {"email": …}.
        recipient_email = address.get("email") if isinstance(address, dict) else None
        if not isinstance(recipient_email, str) or not recipient_email:
            return SendResult(success=False, message="the address has no email")
        payload = {
            "from": self.from_address,
            "to": [recipient_email],
            # The subject rides in the artifact's envelope rather than as a
            # parameter: it is an email concern, and the addressed interface is
            # shared with channels that have no such thing (ADR-161 point 1).
            "subject": artifact.envelope.get("subject") or "",
            "html": artifact.body or "",
        }
        # One-click unsubscribe (RFC 8058; ADR-191): required of bulk senders by
        # Gmail and Yahoo. The URL rides in the envelope like the subject.
        unsubscribe = artifact.envelope.get("list_unsubscribe")
        # Headers a system mail names itself, for mail rules (task-127.10).
        headers = dict(artifact.envelope.get("headers") or {})
        if unsubscribe:
            headers |= {
                "List-Unsubscribe": f"<{unsubscribe}>",
                "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            }
        if headers:
            payload["headers"] = headers
        try:
            response = httpx.post(
                RESEND_API_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    # Resend refuses a second request with the same key for
                    # 24 hours, so even an unforeseen resend cannot duplicate
                    # the mail (task-327).
                    **({"Idempotency-Key": artifact.idempotency_key} if artifact.idempotency_key else {}),
                },
                json=payload,
                timeout=15.0,
            )
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as error:
            # The connection never opened: the request was never sent, so this
            # is a real failure and a retry is safe.
            logger.warning("resend send network error before sending: %s", error)
            return SendResult(success=False, message=f"network error: {error}")
        except httpx.HTTPError as error:
            # Anything later — a read timeout, a connection dropped mid-response —
            # may come after Resend accepted the mail. Maybe sent: never resent
            # (task-327, the user's task-318 decision).
            logger.warning("resend send outcome unknown: %s", error)
            return SendResult(success=False, uncertain=True, message=f"outcome unknown: {error}")

        if response.status_code == 200:
            message_id = response.json().get("id")
            logger.info("resend send ok: to=%s id=%s", recipient_email, message_id)
            return SendResult(success=True, provider_message_id=message_id, message="accepted")

        # Resend errors come back as JSON like {"statusCode","name","message"}.
        try:
            detail = response.json().get("message") or response.text
        except ValueError:
            detail = response.text
        logger.warning("resend send failed: HTTP %s — %s", response.status_code, detail)
        return SendResult(success=False, message=f"HTTP {response.status_code}: {detail}")
