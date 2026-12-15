"""Unit tests for the Web Push adapter (ADR-205, task-427) — no network.

Like `test_resend.py`, these fake `httpx.post` and check what the adapter builds
and how it maps each answer. They go one step further than the Resend tests:
a real browser subscription is simulated with a P-256 key pair, and the request
body is decrypted with the browser's private key, so the test proves the
payload a service worker would receive, not only that some bytes were sent.
"""
import base64
import json

import http_ece
import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from app.delivery.providers.factory import get_provider, providers_for_channel
from app.delivery.providers.webpush import MAX_PAYLOAD_BYTES, WebPushProvider
from app.rendering.renderers.base import RenderedArtifact

ENDPOINT = "https://push.example.invalid/send/abc123"


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _vapid_private_key() -> str:
    """A fresh application-server key, in the env variable's form: base64url of
    the raw 32-byte scalar (what `scripts/generate_vapid_keys.py` prints)."""
    key = ec.generate_private_key(ec.SECP256R1())
    return _b64url(key.private_numbers().private_value.to_bytes(32, "big"))


class Browser:
    """What a browser holds for one subscription: a key pair and a secret."""

    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.auth = b"0123456789abcdef"

    def address(self, endpoint=ENDPOINT) -> dict:
        public = self.key.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        return {"token": endpoint, "platform": "webpush",
                "p256dh": _b64url(public), "auth": _b64url(self.auth)}

    def decrypt(self, body: bytes) -> dict:
        return json.loads(http_ece.decrypt(body, private_key=self.key, auth_secret=self.auth,
                                           version="aes128gcm"))


def _artifact(**fields):
    fields = fields or {"push_title": "Neue Tour", "push_body": "Ab Samstag buchbar",
                        "push_link": "https://example.invalid/tour"}
    return RenderedArtifact(role="payload", media_type="application/json", fields=fields)


class FakeResponse:
    def __init__(self, status_code, headers=None, text=""):
        self.status_code = status_code
        self.headers = headers or {}
        self.text = text


def _provider():
    return WebPushProvider(private_key=_vapid_private_key(), subject="mailto:ops@example.invalid")


def test_sends_an_encrypted_payload_the_browser_can_read(monkeypatch):
    browser = Browser()
    captured = {}

    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return FakeResponse(201, {"Location": "https://push.example.invalid/m/1"})

    monkeypatch.setattr(httpx, "post", fake_post)
    result = _provider().send(browser.address(), _artifact())

    assert result.success and result.provider_message_id == "https://push.example.invalid/m/1"
    assert captured["url"] == ENDPOINT
    headers = captured["headers"]
    assert headers["Content-Encoding"] == "aes128gcm"
    assert headers["Authorization"].startswith("vapid t=") and ",k=" in headers["Authorization"]
    assert int(headers["TTL"]) > 0
    # The service worker receives exactly the renderer's fields.
    assert browser.decrypt(captured["content"]) == {
        "push_title": "Neue Tour", "push_body": "Ab Samstag buchbar",
        "push_link": "https://example.invalid/tour"}


def test_the_vapid_audience_is_the_push_service_origin(monkeypatch):
    """RFC 8292: the JWT's `aud` is the endpoint's origin, not its full URL."""
    captured = {}
    monkeypatch.setattr(httpx, "post", lambda url, **kw: captured.update(kw) or FakeResponse(201))
    _provider().send(Browser().address(), _artifact())
    token = captured["headers"]["Authorization"].split("t=")[1].split(",")[0]
    claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "=="))
    assert claims["aud"] == "https://push.example.invalid"
    assert claims["sub"] == "mailto:ops@example.invalid"


@pytest.mark.parametrize("status", [404, 410])
def test_a_gone_subscription_is_reported_as_gone(monkeypatch, status):
    monkeypatch.setattr(httpx, "post", lambda url, **kw: FakeResponse(status))
    result = _provider().send(Browser().address(), _artifact())
    assert not result.success and result.address_gone and not result.uncertain


@pytest.mark.parametrize("status", [400, 401, 403, 413, 429, 500, 503])
def test_other_refusals_fail_without_marking_the_address(monkeypatch, status):
    monkeypatch.setattr(httpx, "post", lambda url, **kw: FakeResponse(status, text="nope"))
    result = _provider().send(Browser().address(), _artifact())
    assert not result.success and not result.address_gone and not result.uncertain
    assert f"HTTP {status}" in result.message


def test_unset_keys_send_nothing(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("must not send"))
    result = WebPushProvider(private_key="", subject="").send(Browser().address(), _artifact())
    assert not result.success and "VAPID_PRIVATE_KEY" in result.message


def test_an_address_that_is_not_a_subscription_is_refused(monkeypatch):
    """The demo's APNs-style tokens never reach this adapter (stage 1 filters
    by platform), but if one did it fails here rather than at a vendor."""
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("must not send"))
    result = _provider().send({"token": "grathaus-device-0004", "platform": "apns"}, _artifact())
    assert not result.success and "not a web push subscription" in result.message


def test_unusable_subscription_keys_fail_before_sending(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("must not send"))
    address = {**Browser().address(), "p256dh": _b64url(b"not a point")}
    result = _provider().send(address, _artifact())
    assert not result.success and "keys unusable" in result.message


def test_an_oversized_payload_is_refused_before_sending(monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("must not send"))
    result = _provider().send(Browser().address(), _artifact(push_body="x" * MAX_PAYLOAD_BYTES))
    assert not result.success and "at most" in result.message


def test_a_connection_that_never_opened_is_a_plain_failure(monkeypatch):
    def refuse(url, **kw):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "post", refuse)
    result = _provider().send(Browser().address(), _artifact())
    assert not result.success and not result.uncertain


def test_a_lost_answer_is_uncertain(monkeypatch):
    """task-327: after the request left, a timeout may hide an accepted push.
    Push services honour no idempotency key, so it must never be resent."""
    def time_out(url, **kw):
        raise httpx.ReadTimeout("slow")

    monkeypatch.setattr(httpx, "post", time_out)
    result = _provider().send(Browser().address(), _artifact())
    assert not result.success and result.uncertain


def test_the_factory_offers_it_for_push_only():
    assert [p["name"] for p in providers_for_channel("push")] == ["mock", "webpush"]
    assert "webpush" not in [p["name"] for p in providers_for_channel("email")]
    assert isinstance(get_provider("webpush", channel="push"), WebPushProvider)
    with pytest.raises(ValueError, match="cannot deliver on the 'email' channel"):
        get_provider("webpush", channel="email")


def test_it_declares_only_the_webpush_platform():
    assert WebPushProvider.push_platforms == frozenset({"webpush"})
    assert WebPushProvider.channels == frozenset({"push"})


def test_the_key_script_makes_keys_the_adapter_can_sign_with(monkeypatch):
    """`scripts/generate_vapid_keys.py` prints the env form the adapter reads,
    and the public key it prints is the one the signature carries."""
    from scripts.generate_vapid_keys import generate

    keys = generate()
    captured = {}
    monkeypatch.setattr(httpx, "post", lambda url, **kw: captured.update(kw) or FakeResponse(201))
    result = WebPushProvider(private_key=keys["VAPID_PRIVATE_KEY"], subject="mailto:ops@example.invalid").send(
        Browser().address(), _artifact())
    assert result.success
    assert captured["headers"]["Authorization"].endswith(f",k={keys['VAPID_PUBLIC_KEY']}")
