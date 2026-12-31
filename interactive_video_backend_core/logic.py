from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional

from interactive_video_backend_core.models import (
    DecisionSubmission,
    PlaybackEntitlement,
    StreamCredential,
    StreamTokenAuditEvent,
    StreamTokenRequest,
    StreamTokenResponse,
)


class StreamAuthorizationError(PermissionError):
    """Raised when a playback session is not entitled to a requested stream."""


class AbstractStreamSigner(ABC):
    """Provider adapter that signs a stream URL or produces a playback token."""

    @abstractmethod
    async def sign(
        self,
        request: StreamTokenRequest,
        expires_at: datetime,
    ) -> StreamCredential:
        """Create a credential that is valid no later than ``expires_at``."""
        raise NotImplementedError


class AbstractStreamTokenAuditHook(ABC):
    """Optional persistence hook for successful issue and refresh events."""

    @abstractmethod
    async def record_event(self, event: StreamTokenAuditEvent) -> None:
        """Record a token event without persisting the credential itself."""
        raise NotImplementedError


def validate_token_ttl(
    ttl_seconds: int,
    *,
    min_ttl_seconds: int = 30,
    max_ttl_seconds: int = 900,
) -> int:
    """Validate a requested token lifetime against the configured bounds."""
    if min_ttl_seconds <= 0 or max_ttl_seconds < min_ttl_seconds:
        raise ValueError("TTL bounds must be positive and ordered.")
    if not min_ttl_seconds <= ttl_seconds <= max_ttl_seconds:
        raise ValueError(
            f"Token TTL must be between {min_ttl_seconds} and "
            f"{max_ttl_seconds} seconds."
        )
    return ttl_seconds


def validate_stream_entitlement(
    request: StreamTokenRequest,
    entitlement: PlaybackEntitlement,
    *,
    now: Optional[datetime] = None,
) -> None:
    """Raise ``StreamAuthorizationError`` unless this session may access the stream."""
    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        raise ValueError("now must be timezone-aware.")

    if not entitlement.active:
        raise StreamAuthorizationError("Playback session is inactive.")
    if (
        entitlement.user_id != request.user_id
        or entitlement.session_id != request.session_id
    ):
        raise StreamAuthorizationError("Playback session does not match the request.")
    if entitlement.expires_at is not None:
        if entitlement.expires_at.tzinfo is None or entitlement.expires_at.utcoffset() is None:
            raise ValueError("Entitlement expires_at must be timezone-aware.")
        if entitlement.expires_at <= current_time:
            raise StreamAuthorizationError("Playback session has expired.")
    if request.video_id not in entitlement.allowed_video_ids:
        raise StreamAuthorizationError("Playback session is not entitled to this video.")

    allowed_segments = entitlement.allowed_segments_by_video.get(request.video_id)
    if (
        request.segment_id is not None
        and allowed_segments is not None
        and request.segment_id not in allowed_segments
    ):
        raise StreamAuthorizationError(
            "Playback session is not entitled to this video segment."
        )


async def _create_stream_token(
    request: StreamTokenRequest,
    entitlement: PlaybackEntitlement,
    signer: AbstractStreamSigner,
    *,
    action: Literal["issued", "refreshed"],
    min_ttl_seconds: int,
    max_ttl_seconds: int,
    now: Optional[datetime],
    audit_hook: Optional[AbstractStreamTokenAuditHook],
) -> StreamTokenResponse:
    current_time = now or datetime.now(timezone.utc)
    validate_stream_entitlement(request, entitlement, now=current_time)
    ttl_seconds = validate_token_ttl(
        request.ttl_seconds,
        min_ttl_seconds=min_ttl_seconds,
        max_ttl_seconds=max_ttl_seconds,
    )
    expires_at = current_time + timedelta(seconds=ttl_seconds)
    if entitlement.expires_at is not None:
        expires_at = min(expires_at, entitlement.expires_at)
    effective_ttl = int((expires_at - current_time).total_seconds())
    validate_token_ttl(
        effective_ttl,
        min_ttl_seconds=min_ttl_seconds,
        max_ttl_seconds=max_ttl_seconds,
    )

    credential = await signer.sign(request, expires_at)
    effective_expires_at = expires_at
    if credential.expires_at is not None:
        signer_expires_at = datetime.fromtimestamp(
            credential.expires_at / 1000, tz=timezone.utc
        )
        effective_expires_at = min(expires_at, signer_expires_at)

    response = StreamTokenResponse(
        signed_url=credential.signed_url,
        token=credential.token,
        expires_at=effective_expires_at,
        session_id=request.session_id,
        fallback_urls=credential.fallback_urls,
        watermark_metadata=credential.watermark_metadata,
    )
    if audit_hook is not None:
        await audit_hook.record_event(
            StreamTokenAuditEvent(
                action=action,
                user_id=request.user_id,
                session_id=request.session_id,
                video_id=request.video_id,
                segment_id=request.segment_id,
                issued_at=current_time,
                expires_at=effective_expires_at,
                reason=request.reason,
                status_code=request.status_code,
                current_time=request.current_time,
            )
        )
    return response


async def issue_stream_token(
    request: StreamTokenRequest,
    entitlement: PlaybackEntitlement,
    signer: AbstractStreamSigner,
    *,
    min_ttl_seconds: int = 30,
    max_ttl_seconds: int = 900,
    now: Optional[datetime] = None,
    audit_hook: Optional[AbstractStreamTokenAuditHook] = None,
) -> StreamTokenResponse:
    """Validate entitlement and issue a short-lived stream credential."""
    return await _create_stream_token(
        request,
        entitlement,
        signer,
        action="issued",
        min_ttl_seconds=min_ttl_seconds,
        max_ttl_seconds=max_ttl_seconds,
        now=now,
        audit_hook=audit_hook,
    )


async def refresh_stream_token(
    request: StreamTokenRequest,
    entitlement: PlaybackEntitlement,
    signer: AbstractStreamSigner,
    *,
    min_ttl_seconds: int = 30,
    max_ttl_seconds: int = 900,
    now: Optional[datetime] = None,
    audit_hook: Optional[AbstractStreamTokenAuditHook] = None,
) -> StreamTokenResponse:
    """Revalidate entitlement and issue a replacement stream credential."""
    return await _create_stream_token(
        request,
        entitlement,
        signer,
        action="refreshed",
        min_ttl_seconds=min_ttl_seconds,
        max_ttl_seconds=max_ttl_seconds,
        now=now,
        audit_hook=audit_hook,
    )


class DecisionLedgerEngine:
    """Pure business logic engine for interactive video decision flows."""
    
    @staticmethod
    def validate_transition(current_node: str, choice_id: str, allowed_choices: List[str]) -> bool:
        """Ensures the submitted choice is a valid branch path."""
        if choice_id not in allowed_choices:
            raise ValueError(f"Invalid choice '{choice_id}' for node '{current_node}'.")
        return True

    @staticmethod
    def reconstruct_state(decisions: List[DecisionSubmission]) -> tuple[str, float]:
        """Reconstructs the last known valid state from a time-ordered ledger."""
        if not decisions:
            return "start", 0.0
        
        # Sort chronologically just in case
        sorted_decisions = sorted(decisions, key=lambda d: d.timestamp)
        latest = sorted_decisions[-1]
        
        return latest.node_id, latest.timestamp