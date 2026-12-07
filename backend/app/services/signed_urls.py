"""Short-lived HMAC-signed object URLs (local equivalent of S3 presigned GET URLs)."""

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from app.core.config import Settings

FILES_PATH = "/api/v1/files"


@dataclass(frozen=True)
class SignedObject:
    key: str
    content_type: str
    # When set, the link downloads as an attachment with this file name.
    download_name: str | None = None


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _signature(payload: str, settings: Settings) -> str:
    secret = ("files:" + settings.jwt_secret.get_secret_value()).encode()
    return _b64(hmac.new(secret, payload.encode(), hashlib.sha256).digest())


def sign_object_url(
    key: str, content_type: str, settings: Settings, download_name: str | None = None
) -> str:
    """Return a relative URL valid for `signed_url_ttl_seconds`."""
    expires = int(time.time()) + settings.signed_url_ttl_seconds
    claims: dict[str, str | int] = {"k": key, "t": content_type, "e": expires}
    if download_name:
        claims["n"] = download_name
    payload = _b64(json.dumps(claims).encode())
    return f"{FILES_PATH}/{payload}.{_signature(payload, settings)}"


def verify_object_token(token: str, settings: Settings) -> SignedObject | None:
    payload, sep, signature = token.partition(".")
    if not sep or not token.isascii():
        return None
    if not hmac.compare_digest(signature.encode(), _signature(payload, settings).encode()):
        return None
    try:
        data = json.loads(_unb64(payload))
        if int(data["e"]) < time.time():
            return None
        name = data.get("n")
        return SignedObject(
            key=str(data["k"]),
            content_type=str(data["t"]),
            download_name=str(name) if name else None,
        )
    except (ValueError, KeyError, TypeError):
        return None
