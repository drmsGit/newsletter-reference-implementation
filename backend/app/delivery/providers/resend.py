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
from dataclasses import dataclass

import httpx

from app.delivery.providers.base import BatchAnswer, BatchMail, BatchSending, DeliveryProvider, SendResult
from app.rendering.renderers.base import RenderedArtifact

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
RESEND_BATCH_URL = "https://api.resend.com/emails/batch"
DEFAULT_FROM = "onboarding@resend.dev"


class ResendProvider(DeliveryProvider, BatchSending):

    #: Email only, declared rather than discovered. Resend delivers mail; a
    #: push handed to it would fail at the vendor with a message about a
    #: malformed request, which is a bad way to learn about a configuration
    #: mistake. The factory refuses it up front instead (ADR-101).
    channels = frozenset({"email"})
    # Its click event reports the clicked URL, and a tracked link names its
    # content there (task-240).
    click_content_attribution = True
    batch_size = 100
    # The same key with the same content gets the first answer again, for 24
    # hours (Resend's page on idempotency keys, read 2026-12-27).
    repeat_is_safe = True

    def __init__(self, api_key: str | None = None, from_address: str | None = None):
        self.api_key = api_key if api_key is not None else os.environ.get("RESEND_API_KEY")
        self.from_address = from_address or os.environ.get("RESEND_FROM", DEFAULT_FROM)

    def send(self, address: dict, artifact: RenderedArtifact) -> SendResult:
        if not self.api_key:
            return SendResult(success=False, message="RESEND_API_KEY is not set")
        payload = self._payload(address, artifact)
        if payload is None:
            return SendResult(success=False, message="the address has no email")
        answer, body = self._post(RESEND_API_URL, payload, artifact.idempotency_key)
        if answer.outcome == BatchAnswer.ANSWERED:
            message_id = body.get("id") if isinstance(body, dict) else None
            if not message_id:
                # Accepted, says the status, and nothing names the mail: as in
                # a batch, it is not confirmed (Codex 4835b438).
                logger.warning("resend send outcome unknown: the answer has no id")
                return SendResult(success=False, uncertain=True, message="Resend's answer has no id for this mail")
            logger.info("resend send ok: to=%s id=%s", payload["to"][0], message_id)
            return SendResult(success=True, provider_message_id=message_id, message="accepted")
        slow_down = answer.outcome == BatchAnswer.SLOW_DOWN and not answer.unreached
        return SendResult(
            success=False, uncertain=answer.outcome == BatchAnswer.UNCLEAR, message=answer.message,
            wait_seconds=(answer.wait_seconds or 1) if slow_down else None,
        )

    def send_batch(self, mails: list[BatchMail], key: str) -> BatchAnswer:
        if not self.api_key:
            return BatchAnswer(outcome=BatchAnswer.REFUSED, message="RESEND_API_KEY is not set")
        payloads = [self._payload(mail.address, mail.artifact) for mail in mails]
        if None in payloads:
            return BatchAnswer(outcome=BatchAnswer.INVALID, message="an address has no email")
        answer, body = self._post(RESEND_BATCH_URL, payloads, key)
        if answer.outcome != BatchAnswer.ANSWERED:
            return answer
        entries = body.get("data") if isinstance(body, dict) else None
        if not isinstance(entries, list):
            return BatchAnswer(outcome=BatchAnswer.UNCLEAR, message="Resend's answer names no mails")
        # In the order of the request, which its documentation promises.
        answer.results = [
            SendResult(success=True, provider_message_id=entry["id"], message="accepted")
            if isinstance(entry, dict) and entry.get("id")
            else SendResult(success=False, uncertain=True, message="Resend's answer has no id for this mail")
            for entry in entries
        ]
        logger.info("resend batch ok: %d mails", len(entries))
        return answer

    def _payload(self, address: dict, artifact: RenderedArtifact) -> dict | None:
        """One mail as Resend takes it, alone or in a batch. None without an address."""
        # The stored address value (ADR-205 point 3); an email row is
        # {"email": …}.
        recipient_email = address.get("email") if isinstance(address, dict) else None
        if not isinstance(recipient_email, str) or not recipient_email:
            return None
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
        return payload

    def _post(self, url: str, payload, key: str | None) -> tuple["_Answer", object]:
        """The call, what its answer means, and the body of an accepted one."""
        try:
            response = httpx.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    # Resend refuses a second request with the same key for
                    # 24 hours, so even an unforeseen resend cannot duplicate
                    # the mail (task-327).
                    **({"Idempotency-Key": key} if key else {}),
                },
                json=payload,
                # A batch gets longer, but less than a worker is given to stop.
                timeout=15.0 if isinstance(payload, dict) else 30.0,
            )
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as error:
            # The connection never opened: the request was never sent, so
            # trying again is safe.
            logger.warning("resend send network error before sending: %s", error)
            return _Answer(outcome=BatchAnswer.SLOW_DOWN, message=f"network error: {error}", unreached=True), None
        except httpx.HTTPError as error:
            # Anything later — a read timeout, a connection dropped mid-response —
            # may come after Resend accepted the mail (task-327).
            logger.warning("resend send outcome unknown: %s", error)
            return _Answer(outcome=BatchAnswer.UNCLEAR, message=f"outcome unknown: {error}"), None

        try:
            body = response.json()
        except ValueError:
            body = None
        if response.status_code == 200:
            return _Answer(), body

        # Resend errors come back as JSON like {"statusCode","name","message"}.
        fields = body if isinstance(body, dict) else {}
        name, detail = fields.get("name"), fields.get("message") or response.text
        logger.warning("resend send failed: HTTP %s %s — %s", response.status_code, name, detail)
        answer = _Answer(outcome=_meaning(response.status_code, name), message=f"HTTP {response.status_code}: {detail}")
        if answer.outcome == BatchAnswer.SLOW_DOWN:
            answer.wait_seconds = _seconds(getattr(response, "headers", {}).get("retry-after"))
        return answer, None


@dataclass
class _Answer(BatchAnswer):
    #: SLOW_DOWN because no connection could be opened.
    unreached: bool = False


def _meaning(status: int, name: str | None) -> str:
    """Resend's errors page, read 2026-12-27. An allowance that is used up and
    calling too fast are both 429 and differ by name only."""
    if status == 429:
        return BatchAnswer.REFUSED if name and "quota" in name else BatchAnswer.SLOW_DOWN
    if name == "validation_error" or status in (400, 413, 422):
        return BatchAnswer.INVALID
    # 409: a call with this key is still running, or was made with other
    # content. 5xx may come after the mail was accepted.
    if status == 409 or status >= 500:
        return BatchAnswer.UNCLEAR
    return BatchAnswer.REFUSED


def _seconds(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
