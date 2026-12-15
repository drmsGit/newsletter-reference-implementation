"""Print a fresh VAPID key pair for the Web Push adapter (ADR-205, task-427).

Run from `backend/`:

    venv/bin/python -m scripts.generate_vapid_keys

It prints three environment lines. Put them where the installation keeps its
secrets (ADR-152: the environment, never the database or the code):

  VAPID_PRIVATE_KEY  the private key; the adapter signs every push with it
  VAPID_PUBLIC_KEY   not a secret; the website hands it to the browser as the
                     `applicationServerKey` when a visitor subscribes
  VAPID_SUBJECT      a contact the push services may use; replace the
                     placeholder with a real `mailto:` or `https://` address

Generate the pair **once** per installation. Every browser subscription is
bound to the public key it was made with, so a new pair makes every existing
subscription undeliverable until the visitor subscribes again.

Nothing is written to disk and nothing is sent anywhere.
"""
import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def generate() -> dict[str, str]:
    key = ec.generate_private_key(ec.SECP256R1())
    private_raw = key.private_numbers().private_value.to_bytes(32, "big")
    public_raw = key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return {
        "VAPID_PRIVATE_KEY": _b64url(private_raw),
        "VAPID_PUBLIC_KEY": _b64url(public_raw),
        "VAPID_SUBJECT": "mailto:you@example.com",
    }


if __name__ == "__main__":
    for name, value in generate().items():
        print(f"{name}={value}")
