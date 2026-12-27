"""Supabase Storage backend, exercised against a mock HTTP transport (no network)."""

import json

import httpx
import pytest
from pydantic import ValidationError

from app.services.signed_urls import SignedObject
from app.services.storage import (
    InvalidObjectKeyError,
    LocalObjectStorage,
    StorageUnavailableError,
    build_storage,
)
from app.services.supabase_storage import SupabaseObjectStorage
from tests.conftest import make_settings

PROJECT_URL = "https://example-ref.supabase.co"
SECRET = "sb_secret_test_only"  # noqa: S105
BUCKET = "dwbi_project-images"


def _storage(handler) -> tuple[SupabaseObjectStorage, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    storage = SupabaseObjectStorage(
        PROJECT_URL, SECRET, BUCKET, 300, transport=httpx.MockTransport(record)
    )
    return storage, seen


async def test_put_uploads_bytes_with_content_type_and_secret_key_headers() -> None:
    storage, seen = _storage(lambda r: httpx.Response(200, json={"Key": "x"}))

    await storage.put("images/2026/12/abc.png", b"\x89PNG", "image/png")

    [req] = seen
    assert req.method == "POST"
    assert str(req.url) == f"{PROJECT_URL}/storage/v1/object/{BUCKET}/images/2026/12/abc.png"
    assert req.headers["content-type"] == "image/png"
    assert req.headers["x-upsert"] == "false"
    # CDN copies must not outlive the signed URL (TTL 300 s), or deleted images linger.
    assert req.headers["cache-control"] == "max-age=300"
    assert req.headers["authorization"] == f"Bearer {SECRET}"
    assert req.headers["apikey"] == SECRET
    assert req.content == b"\x89PNG"
    await storage.aclose()


async def test_signed_urls_are_batched_and_returned_in_request_order() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body == {"expiresIn": 300, "paths": ["images/a.png", "images/b.png"]}
        # Supabase does not promise response order; answer in reverse.
        return httpx.Response(
            200,
            json=[
                {"path": p, "signedURL": f"/object/sign/{BUCKET}/{p}?token=t", "error": None}
                for p in reversed(body["paths"])
            ],
        )

    storage, seen = _storage(handler)

    urls = await storage.signed_urls(
        [SignedObject("images/a.png", "image/png"), SignedObject("images/b.png", "image/png")]
    )

    assert len(seen) == 1
    assert str(seen[0].url) == f"{PROJECT_URL}/storage/v1/object/sign/{BUCKET}"
    assert urls == [
        f"{PROJECT_URL}/storage/v1/object/sign/{BUCKET}/images/a.png?token=t",
        f"{PROJECT_URL}/storage/v1/object/sign/{BUCKET}/images/b.png?token=t",
    ]
    await storage.aclose()


async def test_document_urls_request_an_attachment_download() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        paths = json.loads(request.content)["paths"]
        return httpx.Response(
            200,
            json=[
                {"path": p, "signedURL": f"/object/sign/{BUCKET}/{p}?token=t", "error": None}
                for p in paths
            ],
        )

    storage, _ = _storage(handler)

    [image_url, doc_url] = await storage.signed_urls(
        [
            SignedObject("images/a.png", "image/png"),
            SignedObject("documents/b.pdf", "application/pdf", "Quote 1&2.pdf"),
        ]
    )

    assert image_url.endswith("?token=t")
    assert doc_url.endswith("documents/b.pdf?token=t&download=Quote%201%262.pdf")
    await storage.aclose()


async def test_signed_urls_with_no_objects_makes_no_request() -> None:
    storage, seen = _storage(lambda r: httpx.Response(500))

    assert await storage.signed_urls([]) == []
    assert seen == []
    await storage.aclose()


async def test_missing_object_gets_no_url_and_others_still_sign() -> None:
    # Supabase's per-path answer for an object that no longer exists (HTTP 200 overall).
    storage, _ = _storage(
        lambda r: httpx.Response(
            200,
            json=[
                {
                    "path": "images/gone.png",
                    "signedURL": None,
                    "error": "Either the object does not exist or you do not have access to it",
                },
                {"path": "images/ok.png", "signedURL": "/object/sign/b/images/ok.png?token=t"},
            ],
        )
    )

    urls = await storage.signed_urls(
        [SignedObject("images/gone.png", "image/png"), SignedObject("images/ok.png", "image/png")]
    )

    assert urls[0] is None
    assert urls[1] == f"{PROJECT_URL}/storage/v1/object/sign/b/images/ok.png?token=t"
    await storage.aclose()


async def test_unexpected_signing_error_raises_storage_unavailable() -> None:
    storage, _ = _storage(
        lambda r: httpx.Response(
            200, json=[{"path": "images/a.png", "signedURL": None, "error": "Internal error"}]
        )
    )

    with pytest.raises(StorageUnavailableError):
        await storage.signed_urls([SignedObject("images/a.png", "image/png")])
    await storage.aclose()


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (200, {"id": "x"}, True),
        (404, {"code": "not_found"}, False),
        (400, {"statusCode": "404", "code": "NoSuchKey", "error": "not_found"}, False),
    ],
)
async def test_exists_maps_missing_objects_to_false(status, body, expected) -> None:
    storage, seen = _storage(lambda r: httpx.Response(status, json=body))

    assert await storage.exists("images/a.png") is expected
    assert str(seen[0].url) == f"{PROJECT_URL}/storage/v1/object/info/{BUCKET}/images/a.png"
    await storage.aclose()


async def test_exists_raises_on_auth_failure_instead_of_reporting_missing() -> None:
    storage, _ = _storage(lambda r: httpx.Response(403, json={"code": "Unauthorized"}))

    with pytest.raises(StorageUnavailableError):
        await storage.exists("images/a.png")
    await storage.aclose()


async def test_delete_sends_prefixes_body() -> None:
    storage, seen = _storage(lambda r: httpx.Response(200, json=[]))

    await storage.delete("images/a.png")

    assert seen[0].method == "DELETE"
    assert str(seen[0].url) == f"{PROJECT_URL}/storage/v1/object/{BUCKET}"
    assert json.loads(seen[0].content) == {"prefixes": ["images/a.png"]}
    await storage.aclose()


async def test_network_error_becomes_storage_unavailable() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    storage, _ = _storage(boom)

    with pytest.raises(StorageUnavailableError) as exc:
        await storage.put("images/a.png", b"x", "image/png")
    assert exc.value.status_code == 503
    assert SECRET not in str(exc.value)
    await storage.aclose()


@pytest.mark.parametrize("key", ["", "/abs.png", "images/../../etc", "a\\b.png"])
async def test_unsafe_keys_are_rejected_before_any_request(key: str) -> None:
    storage, seen = _storage(lambda r: httpx.Response(200))

    with pytest.raises(InvalidObjectKeyError):
        await storage.put(key, b"x", "image/png")
    assert seen == []
    await storage.aclose()


async def test_ensure_bucket_creates_a_private_bucket() -> None:
    storage, seen = _storage(lambda r: httpx.Response(200, json={}))

    assert await storage.ensure_bucket(1024, ["image/png"]) is True

    [request] = seen
    body = json.loads(request.content)
    assert body["id"] == BUCKET
    assert body["public"] is False
    assert body["allowed_mime_types"] == ["image/png"]
    await storage.aclose()


async def test_ensure_bucket_updates_the_rules_of_an_existing_bucket() -> None:
    storage, seen = _storage(lambda r: httpx.Response(409 if r.method == "POST" else 200, json={}))

    assert await storage.ensure_bucket(1024, ["image/png", "video/mp4"]) is False

    update = seen[1]
    assert update.method == "PUT"
    assert str(update.url) == f"{PROJECT_URL}/storage/v1/bucket/{BUCKET}"
    body = json.loads(update.content)
    assert body["public"] is False
    assert body["file_size_limit"] == 1024
    assert body["allowed_mime_types"] == ["image/png", "video/mp4"]
    await storage.aclose()


async def test_ensure_bucket_reports_a_refused_update() -> None:
    storage, _ = _storage(lambda r: httpx.Response(409 if r.method == "POST" else 403, json={}))

    with pytest.raises(StorageUnavailableError):
        await storage.ensure_bucket(1024, ["image/png"])
    await storage.aclose()


# --- Settings and factory -------------------------------------------------------------


def test_local_backend_is_the_default() -> None:
    assert isinstance(build_storage(make_settings()), LocalObjectStorage)


async def test_supabase_backend_is_built_from_settings() -> None:
    settings = make_settings(
        storage_backend="supabase", supabase_url=PROJECT_URL, supabase_secret_key=SECRET
    )
    storage = build_storage(settings)

    assert isinstance(storage, SupabaseObjectStorage)
    assert storage.bucket == BUCKET
    await storage.aclose()


@pytest.mark.parametrize(
    "overrides",
    [
        {"supabase_secret_key": SECRET},  # missing URL
        {"supabase_url": "http://insecure.example", "supabase_secret_key": SECRET},
        {"supabase_url": PROJECT_URL},  # missing key
        {
            "supabase_url": PROJECT_URL,
            "supabase_secret_key": SECRET,
            "supabase_storage_bucket": "avatars",  # missing dwbi_project- prefix
        },
    ],
)
def test_supabase_backend_rejects_incomplete_or_unsafe_settings(overrides) -> None:
    with pytest.raises(ValidationError):
        make_settings(storage_backend="supabase", **overrides)


def test_secret_key_is_not_exposed_in_settings_repr() -> None:
    settings = make_settings(
        storage_backend="supabase", supabase_url=PROJECT_URL, supabase_secret_key=SECRET
    )
    assert SECRET not in repr(settings)
