"""Supabase Storage backend: a private bucket reached through the Storage REST API.

The backend authenticates with the project's secret (service role) key, which never
leaves the server. Objects are read by the browser only through short-lived signed
URLs issued after the API has authorised the request.

Endpoints mirror the official storage3 client:
  upload   POST   /object/{bucket}/{key}
  delete   DELETE /object/{bucket}            {"prefixes": [key]}
  exists   GET    /object/info/{bucket}/{key}
  sign     POST   /object/sign/{bucket}       {"expiresIn": s, "paths": [...]}
  bucket   POST   /bucket                      (create; see `ensure_bucket`)
"""

import logging
from collections.abc import Sequence
from urllib.parse import quote

import httpx

from app.core.config import Settings
from app.services.signed_urls import SignedObject
from app.services.storage import StorageUnavailableError, validate_object_key

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 15.0
MISSING_OBJECT_CODES = {"NoSuchKey", "not_found"}
# Per-path signing error for an object that is gone. The secret key can read every
# object, so "you do not have access" in this message cannot be the cause.
MISSING_OBJECT_SIGN_ERROR = "does not exist"
HTTP_NOT_FOUND = 404
HTTP_BAD_REQUEST = 400
HTTP_CONFLICT = 409


def _path(key: str) -> str:
    return quote(validate_object_key(key), safe="/")


def _error_code(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if not isinstance(body, dict):
        return ""
    return str(body.get("code") or body.get("error") or body.get("statusCode") or "")


def _with_download(url: str, download_name: str | None) -> str:
    """Ask Supabase to serve the object as an attachment named `download_name`."""
    if not download_name:
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}download={quote(download_name, safe='')}"


class SupabaseObjectStorage:
    def __init__(
        self,
        project_url: str,
        secret_key: str,
        bucket: str,
        ttl_seconds: int,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._storage_url = project_url.rstrip("/") + "/storage/v1"
        self.bucket = bucket
        self._ttl = ttl_seconds
        self._client = httpx.AsyncClient(
            base_url=self._storage_url,
            headers={"apikey": secret_key, "Authorization": f"Bearer {secret_key}"},
            timeout=REQUEST_TIMEOUT_SECONDS,
            transport=transport,
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> "SupabaseObjectStorage":
        if not (settings.supabase_url and settings.supabase_secret_key):
            raise ValueError("SUPABASE_URL and SUPABASE_SECRET_KEY are required")
        return cls(
            settings.supabase_url,
            settings.supabase_secret_key.get_secret_value(),
            settings.supabase_storage_bucket,
            settings.signed_url_ttl_seconds,
        )

    async def _request(self, method: str, url: str, **kwargs: object) -> httpx.Response:
        try:
            return await self._client.request(method, url, **kwargs)  # type: ignore[arg-type]
        except httpx.HTTPError as exc:
            # Never log the request: its headers carry the secret key.
            logger.warning("supabase storage %s failed: %s", method, type(exc).__name__)
            raise StorageUnavailableError("Image storage is unavailable") from exc

    @staticmethod
    def _raise_for_status(response: httpx.Response, action: str) -> None:
        if response.is_success:
            return
        logger.warning(
            "supabase storage %s refused: status=%s code=%s",
            action,
            response.status_code,
            _error_code(response),
        )
        raise StorageUnavailableError("Image storage refused the request")

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        response = await self._request(
            "POST",
            f"/object/{self.bucket}/{_path(key)}",
            content=data,
            headers={
                "Content-Type": content_type,
                "x-upsert": "false",
                # Supabase's CDN caches signed-URL responses for this long (default
                # 3600 s). Keep it within the URL lifetime so a deleted image stops
                # being served once its URL expires.
                "Cache-Control": f"max-age={self._ttl}",
            },
        )
        self._raise_for_status(response, "upload")

    async def delete(self, key: str) -> None:
        response = await self._request(
            "DELETE", f"/object/{self.bucket}", json={"prefixes": [validate_object_key(key)]}
        )
        self._raise_for_status(response, "delete")

    async def exists(self, key: str) -> bool:
        response = await self._request("GET", f"/object/info/{self.bucket}/{_path(key)}")
        if response.is_success:
            return True
        if response.status_code == HTTP_NOT_FOUND or (
            response.status_code == HTTP_BAD_REQUEST
            and _error_code(response) in MISSING_OBJECT_CODES
        ):
            return False
        self._raise_for_status(response, "exists")
        return False  # unreachable: _raise_for_status raises on every non-success

    async def signed_urls(self, objects: Sequence[SignedObject]) -> list[str | None]:
        """One URL per object, in order; None for an object missing from the bucket."""
        if not objects:
            return []
        paths = [validate_object_key(o.key) for o in objects]
        response = await self._request(
            "POST",
            f"/object/sign/{self.bucket}",
            json={"expiresIn": self._ttl, "paths": paths},
        )
        self._raise_for_status(response, "sign")
        by_path: dict[str, str | None] = {}
        for item in response.json():
            signed, error = item.get("signedURL"), item.get("error") or ""
            if MISSING_OBJECT_SIGN_ERROR in error.lower():
                # One lost file must not hide the others on the same issue.
                logger.warning("stored object missing from bucket: %s", item["path"])
                by_path[item["path"]] = None
                continue
            if error or not signed:
                raise StorageUnavailableError("Image storage could not sign a URL")
            by_path[item["path"]] = self._storage_url + signed
        return [
            None if by_path[p] is None else _with_download(by_path[p], o.download_name)
            for p, o in zip(paths, objects, strict=True)
        ]

    async def ensure_bucket(self, max_bytes: int, allowed_types: Sequence[str]) -> bool:
        """Create the private bucket, or bring an existing one's rules up to date.

        Returns True when created.
        """
        rules = {
            "public": False,
            "file_size_limit": max_bytes,
            "allowed_mime_types": list(allowed_types),
        }
        response = await self._request(
            "POST", "/bucket", json={"id": self.bucket, "name": self.bucket, **rules}
        )
        if response.is_success:
            return True
        if response.status_code == HTTP_CONFLICT or "already exists" in response.text.lower():
            updated = await self._request("PUT", f"/bucket/{self.bucket}", json=rules)
            self._raise_for_status(updated, "update bucket")
            return False
        self._raise_for_status(response, "create bucket")
        return False  # unreachable: _raise_for_status raises on every non-success

    async def aclose(self) -> None:
        await self._client.aclose()
