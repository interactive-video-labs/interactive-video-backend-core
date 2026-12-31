from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from interactive_video_backend_core.logic import (
    AbstractStreamSigner,
    AbstractStreamTokenAuditHook,
    StreamAuthorizationError,
    issue_stream_token,
    refresh_stream_token,
    validate_token_ttl,
)
from interactive_video_backend_core.models import (
    CdnCandidate,
    PlaybackEntitlement,
    StreamCredential,
    StreamTokenAuditEvent,
    StreamTokenRequest,
    normalize_expires_at_ms,
)


class FakeSigner(AbstractStreamSigner):
    def __init__(self) -> None:
        self.calls = []

    async def sign(
        self, request: StreamTokenRequest, expires_at: datetime
    ) -> StreamCredential:
        self.calls.append((request, expires_at))
        return StreamCredential(
            signed_url=f"https://cdn.example/{request.video_id}?expires={int(expires_at.timestamp())}",
            watermark_metadata={"viewer": request.user_id},
        )


class FakeAuditHook(AbstractStreamTokenAuditHook):
    def __init__(self) -> None:
        self.events = []

    async def record_event(self, event: StreamTokenAuditEvent) -> None:
        self.events.append(event)


def _request(**overrides: object) -> StreamTokenRequest:
    values: dict[str, object] = {
        "user_id": "viewer-1",
        "session_id": "session-1",
        "video_id": "video-1",
        "segment_id": "segment-1",
        "ttl_seconds": 60,
    }
    values.update(overrides)
    return StreamTokenRequest.model_validate(values)


def _entitlement(**overrides: object) -> PlaybackEntitlement:
    values: dict[str, object] = {
        "user_id": "viewer-1",
        "session_id": "session-1",
        "allowed_video_ids": {"video-1"},
        "allowed_segments_by_video": {"video-1": {"segment-1"}},
    }
    values.update(overrides)
    return PlaybackEntitlement.model_validate(values)


@pytest.mark.parametrize("ttl_seconds", [29, 901])
def test_validate_token_ttl_rejects_values_outside_default_bounds(ttl_seconds):
    with pytest.raises(ValueError, match="Token TTL must be between"):
        validate_token_ttl(ttl_seconds)


@pytest.mark.asyncio
async def test_issue_stream_token_validates_and_audits():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    signer = FakeSigner()
    audit = FakeAuditHook()

    response = await issue_stream_token(
        _request(),
        _entitlement(expires_at=now + timedelta(minutes=5)),
        signer,
        now=now,
        audit_hook=audit,
    )

    assert response.signed_url is not None
    assert response.signed_url.startswith("https://cdn.example/video-1?")
    assert response.token is None
    assert response.expires_at == now + timedelta(seconds=60)
    assert response.session_id == "session-1"
    assert response.watermark_metadata == {"viewer": "viewer-1"}
    assert audit.events[0].action == "issued"
    assert len(signer.calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("token_request", "entitlement", "message"),
    [
        (
            _request(),
            _entitlement(expires_at=datetime(2026, 11, 30, tzinfo=timezone.utc)),
            "expired",
        ),
        (
            _request(user_id="other-viewer"),
            _entitlement(),
            "does not match",
        ),
        (
            _request(segment_id="segment-unauthorized"),
            _entitlement(),
            "not entitled",
        ),
    ],
)
async def test_issue_stream_token_rejects_expired_or_unauthorized_sessions(
    token_request, entitlement, message
):
    signer = FakeSigner()

    with pytest.raises(StreamAuthorizationError, match=message):
        await issue_stream_token(
            token_request,
            entitlement,
            signer,
            now=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )

    assert signer.calls == []


@pytest.mark.asyncio
async def test_refresh_rechecks_entitlement_and_records_refresh_event():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    signer = FakeSigner()
    audit = FakeAuditHook()

    response = await refresh_stream_token(
        _request(),
        _entitlement(expires_at=now + timedelta(seconds=45)),
        signer,
        now=now,
        audit_hook=audit,
    )

    assert response.expires_at == now + timedelta(seconds=45)
    assert audit.events[0].action == "refreshed"
    assert signer.calls[0][1] == response.expires_at


def test_normalize_expires_at_ms_supports_aware_datetime_and_epoch_ms():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    expected_ms = int(now.timestamp() * 1000)

    assert normalize_expires_at_ms(None) is None
    assert normalize_expires_at_ms(now) == expected_ms
    assert normalize_expires_at_ms(expected_ms) == expected_ms
    assert normalize_expires_at_ms(float(expected_ms)) == expected_ms

    with pytest.raises(ValueError, match="timezone-aware"):
        normalize_expires_at_ms(datetime(2026, 12, 1))
    with pytest.raises(ValueError, match="finite non-negative"):
        normalize_expires_at_ms(-1)
    with pytest.raises(ValueError, match="finite non-negative"):
        normalize_expires_at_ms(float("inf"))
    with pytest.raises(ValueError, match="timezone-aware datetime"):
        normalize_expires_at_ms(True)


def test_cdn_candidate_and_response_alias_serialization():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    expected_ms = int(now.timestamp() * 1000)

    candidate = CdnCandidate(
        id="backup-eu",
        url="https://backup-eu.example/video-1.m3u8?sig=abc",
        expires_at=now,
    )
    assert candidate.expires_at == expected_ms
    assert candidate.model_dump(mode="json", by_alias=True) == {
        "id": "backup-eu",
        "url": "https://backup-eu.example/video-1.m3u8?sig=abc",
        "expiresAt": expected_ms,
    }
    alias_candidate = CdnCandidate.model_validate(
        {
            "id": "backup-us",
            "url": "https://backup-us.example/video-1.m3u8?sig=def",
            "expiresAt": now,
        }
    )
    assert alias_candidate.expires_at == expected_ms


@pytest.mark.asyncio
async def test_signer_returns_fallback_urls_and_clamps_expires_at():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    earlier = now + timedelta(seconds=45)
    earlier_ms = int(earlier.timestamp() * 1000)

    class MultiCdnSigner(AbstractStreamSigner):
        async def sign(
            self, request: StreamTokenRequest, expires_at: datetime
        ) -> StreamCredential:
            return StreamCredential(
                signed_url=f"https://primary.example/{request.video_id}?exp={int(expires_at.timestamp())}",
                expires_at=earlier,
                fallback_urls=[
                    CdnCandidate(
                        id="backup-1",
                        url="https://backup-1.example/video-1.m3u8?sig=secret1",
                        expires_at=earlier_ms,
                    ),
                    CdnCandidate(
                        id="backup-2",
                        url="https://backup-2.example/video-1.m3u8?sig=secret2",
                    ),
                ],
            )

    response = await issue_stream_token(
        _request(ttl_seconds=120),
        _entitlement(expires_at=now + timedelta(minutes=5)),
        MultiCdnSigner(),
        now=now,
    )

    assert response.expires_at == earlier
    assert response.expires_at_ms == earlier_ms
    dumped = response.model_dump(mode="json", by_alias=True)
    assert dumped["expiresAt"] == earlier_ms
    assert [item["id"] for item in dumped["fallbackUrls"]] == ["backup-1", "backup-2"]
    assert dumped["fallbackUrls"][0]["expiresAt"] == earlier_ms
    assert dumped["fallbackUrls"][1]["expiresAt"] is None


@pytest.mark.asyncio
async def test_signer_cannot_extend_expires_at_past_entitlement():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    entitlement_expiry = now + timedelta(seconds=45)

    class ExtendingSigner(AbstractStreamSigner):
        async def sign(
            self, request: StreamTokenRequest, expires_at: datetime
        ) -> StreamCredential:
            return StreamCredential(
                signed_url="https://primary.example/video-1?sig=abc",
                expires_at=expires_at + timedelta(hours=1),
            )

    response = await issue_stream_token(
        _request(ttl_seconds=60),
        _entitlement(expires_at=entitlement_expiry),
        ExtendingSigner(),
        now=now,
    )

    assert response.expires_at == entitlement_expiry
    assert response.expires_at_ms == int(entitlement_expiry.timestamp() * 1000)


@pytest.mark.asyncio
async def test_refresh_forwards_failover_context_and_redacts_audit_event():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    signer = FakeSigner()
    audit = FakeAuditHook()

    request = StreamTokenRequest.model_validate(
        {
            "user_id": "viewer-1",
            "session_id": "session-1",
            "video_id": "video-1",
            "segment_id": "segment-1",
            "ttl_seconds": 60,
            "reason": "cdn_failover",
            "failedUrl": "https://cdn-primary.example/video-1.m3u8?sig=supersecret",
            "statusCode": 503,
            "currentTime": 42.5,
        }
    )

    response = await refresh_stream_token(
        request,
        _entitlement(expires_at=now + timedelta(minutes=5)),
        signer,
        now=now,
        audit_hook=audit,
    )

    seen_request = signer.calls[0][0]
    assert seen_request.reason == "cdn_failover"
    assert seen_request.failed_url == "https://cdn-primary.example/video-1.m3u8?sig=supersecret"
    assert seen_request.status_code == 503
    assert seen_request.current_time == 42.5

    event = audit.events[0]
    assert event.action == "refreshed"
    assert event.reason == "cdn_failover"
    assert event.status_code == 503
    assert event.current_time == 42.5

    event_payload = event.model_dump(mode="json")
    assert "signed_url" not in event_payload
    assert "token" not in event_payload
    assert "fallback_urls" not in event_payload
    assert "failed_url" not in event_payload
    assert "supersecret" not in str(event_payload)
    assert response.signed_url not in str(event_payload)


def test_audit_event_forbids_credential_fields():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)

    with pytest.raises(ValidationError):
        StreamTokenAuditEvent.model_validate(
            {
                "action": "refreshed",
                "user_id": "viewer-1",
                "session_id": "session-1",
                "video_id": "video-1",
                "issued_at": now,
                "expires_at": now + timedelta(seconds=60),
                "signed_url": "https://cdn.example/video-1?sig=secret",
            }
        )
