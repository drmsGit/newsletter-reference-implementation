"""Web Push adapter — the first real push provider behind the `DeliveryProvider`
contract (ADR-205; ADR-100/101).

Same shape and posture as the Resend adapter for email and the Claude adapter
for AI: one file, credentials from the environment, httpx for the call, and a
`SendResult` that never raises. Nothing above it learns that the push went out
through a browser vendor's push service rather than through APNs or FCM.

Web Push is three open standards, not a vendor account:
  RFC 8030  the push service the subscription's endpoint points at (Google,
            Mozilla, Apple, …) takes one POST per message;
  RFC 8291  the payload is encrypted for that one browser (aes128gcm), with the
            subscription's `p256dh` key and `auth` secret — `http-ece`;
  RFC 8292  the request is signed with our VAPID key, so the push service knows
            which application server is talking — `py-vapid`.

Credentials come from the environment, never code or the DB (ADR-152):
  VAPID_PRIVATE_KEY   the application server's private key, base64url of the
                      raw 32-byte P-256 scalar                     [required]
  VAPID_SUBJECT       a contact for the push services: "mailto:…" or
                      "https://…"                                  [required]
  VAPID_PUBLIC_KEY    not read here — the signature carries the public key
                      derived from the private one. The website needs it as
                      the browser's `applicationServerKey` (task-428).
`backend/scripts/generate_vapid_keys.py` prints a fresh set of all three.

**Capabilities** (ADR-101): channel `push`, platform `webpush` only, one
message per request, per-recipient feedback. Bounce *and* complaint arrive as
the push service's synchronous answer: a 404 or 410 means the subscription is
gone, whether it expired or the visitor revoked permission, and the two cannot
be told apart (ADR-205 points 5 and 6). There is no webhook and no inbound
adapter. Clicks are not attributed to content (`click_content_attribution`
stays False until the website's service worker reports them).

**How each answer maps** (ADR-205 point 5; task-327 for the uncertain case):
  201 / 202          accepted
  404 / 410          the subscription is gone: `address_gone`, the send loop
                     marks that address expired
  429 / 5xx          the push service refused for now: failed, may be retried
  400 / 401 / 403 /  our fault — a bad payload, a key the service does not
  413 / other        accept: failed, with the status in the message
  connection never   failed, safe to retry
  opened
  any later error    `uncertain`: it may have been delivered, never resent
"""
import base64
import json
import logging
import os
from urllib.parse import urlsplit

import http_ece
import httpx
from cryptography.hazmat.primitives.asymmetric import ec
from py_vapid import Vapid02, VapidException

from app.delivery.providers.base import DeliveryProvider, SendResult
from app.rendering.renderers.base import RenderedArtifact

logger = logging.getLogger(__name__)

PLATFORM = "webpush"

#: How long the push service keeps an undelivered message, in seconds. A
#: newsletter push a browser only sees four weeks later is noise; a day lets a
#: laptop that was shut overnight still get it.
TTL_SECONDS = 24 * 60 * 60

#: RFC 8291 allows 4096 bytes of encrypted body in one record. The record adds
#: an 86-byte header, a 16-byte tag and one padding delimiter, so this is what
#: the JSON payload itself may take. Refused before sending rather than left
#: for the push service to answer 413.
MAX_PAYLOAD_BYTES = 4096 - 86 - 16 - 1

TIMEOUT = 15.0


def _b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class WebPushProvider(DeliveryProvider):

    #: Push only, and of push only browser subscriptions: an APNs or FCM token
    #: on the same channel is not something a browser push service can
    #: deliver, so stage 1 never hands one to this adapter (ADR-205 point 3).
    channels = frozenset({"push"})
    push_platforms = frozenset({PLATFORM})

    def __init__(self, private_key: str | None = None, subject: str | None = None):
        self.private_key = private_key if private_key is not None else os.environ.get("VAPID_PRIVATE_KEY")
        self.subject = subject if subject is not None else os.environ.get("VAPID_SUBJECT")

    def send(self, address: dict, artifact: RenderedArtifact) -> SendResult:
        if not self.private_key or not self.subject:
            return SendResult(success=False, message="VAPID_PRIVATE_KEY or VAPID_SUBJECT is not set")

        endpoint = address.get("token") if isinstance(address, dict) else None
        p256dh = address.get("p256dh") if isinstance(address, dict) else None
        auth = address.get("auth") if isinstance(address, dict) else None
        if not (isinstance(endpoint, str) and endpoint.startswith("https://") and p256dh and auth):
            return SendResult(success=False, message="the address is not a web push subscription")

        payload = json.dumps(artifact.fields or {}, ensure_ascii=False, separators=(",", ":")).encode()
        if len(payload) > MAX_PAYLOAD_BYTES:
            return SendResult(
                success=False,
                message=f"the push payload is {len(payload)} bytes; web push carries at most {MAX_PAYLOAD_BYTES}",
            )

        try:
            body = http_ece.encrypt(
                payload,
                # A fresh key per message, as RFC 8291 requires; the receiver
                # finds its public half in the record header.
                private_key=ec.generate_private_key(ec.SECP256R1()),
                dh=_b64url_decode(p256dh),
                auth_secret=_b64url_decode(auth),
                version="aes128gcm",
            )
            parts = urlsplit(endpoint)
            vapid = Vapid02.from_raw(self.private_key.encode())
            headers = vapid.sign({"aud": f"{parts.scheme}://{parts.netloc}", "sub": self.subject})
        except (ValueError, TypeError, VapidException, http_ece.ECEException) as error:
            # A malformed key on either side. Nothing was sent.
            logger.warning("web push not sent, keys unusable: %s", error)
            return SendResult(success=False, message=f"web push keys unusable: {error}")

        headers.update({
            "TTL": str(TTL_SECONDS),
            "Content-Encoding": "aes128gcm",
            "Content-Type": "application/octet-stream",
            "Urgency": "normal",
        })
        try:
            response = httpx.post(endpoint, content=body, headers=headers, timeout=TIMEOUT)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as error:
            # The connection never opened: nothing reached the push service, so
            # this is a real failure and a retry is safe.
            logger.warning("web push network error before sending: %s", error)
            return SendResult(success=False, message=f"network error: {error}")
        except httpx.HTTPError as error:
            # Anything later may come after the push service accepted it. Push
            # services honour no idempotency key, so a resend would be a second
            # notification: recorded uncertain, never resent (task-327).
            logger.warning("web push outcome unknown: %s", error)
            return SendResult(success=False, uncertain=True, message=f"outcome unknown: {error}")

        status = response.status_code
        if status in (201, 202):
            # The push service names the message in Location; not every
            # service sends one.
            message_id = response.headers.get("Location")
            logger.info("web push ok: host=%s id=%s", parts.netloc, message_id)
            return SendResult(success=True, provider_message_id=message_id, message="accepted")
        if status in (404, 410):
            logger.info("web push subscription gone: host=%s HTTP %s", parts.netloc, status)
            return SendResult(success=False, address_gone=True,
                              message=f"HTTP {status}: the subscription is gone")

        detail = (response.text or "").strip()[:300]
        if status == 429 or status >= 500:
            reason = "the push service refused for now"
        else:
            reason = "the push service rejected the request"
        logger.warning("web push failed: host=%s HTTP %s — %s", parts.netloc, status, detail)
        return SendResult(success=False, message=f"HTTP {status}: {reason}" + (f" — {detail}" if detail else ""))
