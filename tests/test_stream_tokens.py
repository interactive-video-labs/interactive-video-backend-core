from datetime import datetime, timedelta, timezone

import pytest

from interactive_video_backend_core.logic import (
    AbstractStreamSigner,
    AbstractStreamTokenAuditHook,
    StreamAuthorizationError,
    issue_stream_token,
    refresh_stream_token,
    validate_token_ttl,
)
from interactive_video_backend_core.models import (
    PlaybackEntitlement,
    StreamCredential,
    StreamTokenAuditEvent,
    StreamTokenRequest,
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
