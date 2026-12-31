from datetime import datetime
import math
from typing import Any, Dict, Literal, Optional

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

RefreshReason = Literal["prefetch", "expiring", "unauthorized", "cdn_failover"]


def normalize_expires_at_ms(value: datetime | int | float | None) -> Optional[int]:
    """Normalize a timezone-aware datetime or epoch-ms number to integer milliseconds."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(
            "expires_at must be a timezone-aware datetime or finite epoch ms number."
        )
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("expires_at must be timezone-aware.")
        return int(value.timestamp() * 1000)
    if isinstance(value, (int, float)):
        if not math.isfinite(value) or value < 0:
            raise ValueError(
                "expires_at must be a finite non-negative epoch ms timestamp."
            )
        return int(value)
    raise ValueError(
        "expires_at must be a timezone-aware datetime or finite epoch ms number."
    )


class CdnCandidate(BaseModel):
    """Fallback CDN candidate compatible with ``@interactive-video-labs/core``."""

    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., min_length=1)
    url: str = Field(..., min_length=1)
    expires_at: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("expires_at", "expiresAt"),
        serialization_alias="expiresAt",
        description="Optional expiry timestamp in epoch milliseconds.",
    )

    @field_validator("expires_at", mode="before")
    @classmethod
    def _normalize_expires_at(cls, value: Any) -> Optional[int]:
        return normalize_expires_at_ms(value)


class DecisionSubmission(BaseModel):
    user_id: str
    session_id: str
    video_id: str
    node_id: str
    choice_id: str
    timestamp: float = Field(..., description="Playback timestamp in seconds")
    metadata: Optional[Dict[str, Any]] = None

class SessionResumeResponse(BaseModel):
    user_id: str
    session_id: str
    video_id: str
    last_node_id: str
    last_timestamp: float
    decision_history: list[DecisionSubmission] = Field(default_factory=list)
    updated_at: datetime


class PlaybackEntitlement(BaseModel):
    """Host-provided authorization state for one playback session."""

    user_id: str
    session_id: str
    active: bool = True
    expires_at: Optional[datetime] = None
    allowed_video_ids: set[str] = Field(default_factory=set)
    allowed_segments_by_video: Dict[str, set[str]] = Field(default_factory=dict)


class StreamTokenRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: str
    session_id: str
    video_id: str
    segment_id: Optional[str] = None
    ttl_seconds: int = Field(default=300, gt=0)
    reason: Optional[RefreshReason] = None
    failed_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("failed_url", "failedUrl"),
        serialization_alias="failedUrl",
        min_length=1,
    )
    status_code: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("status_code", "statusCode"),
        serialization_alias="statusCode",
        ge=100,
        le=599,
    )
    current_time: Optional[float] = Field(
        default=None,
        validation_alias=AliasChoices("current_time", "currentTime"),
        serialization_alias="currentTime",
        ge=0,
        description="Playback timestamp in seconds when refresh was requested.",
    )


class StreamCredential(BaseModel):
    """Credential material returned by a provider-specific signer."""

    model_config = ConfigDict(populate_by_name=True)

    signed_url: Optional[str] = Field(default=None, min_length=1)
    token: Optional[str] = Field(default=None, min_length=1)
    expires_at: Optional[int] = Field(
        default=None,
        validation_alias=AliasChoices("expires_at", "expiresAt"),
        serialization_alias="expiresAt",
        description="Optional credential expiry timestamp in epoch milliseconds.",
    )
    fallback_urls: list[CdnCandidate] = Field(
        default_factory=list,
        validation_alias=AliasChoices("fallback_urls", "fallbackUrls"),
        serialization_alias="fallbackUrls",
        description="Optional ordered fallback CDN candidates for failover.",
    )
    watermark_metadata: Optional[Dict[str, Any]] = None

    @field_validator("expires_at", mode="before")
    @classmethod
    def _normalize_expires_at(cls, value: Any) -> Optional[int]:
        return normalize_expires_at_ms(value)

    @model_validator(mode="after")
    def require_credential(self) -> "StreamCredential":
        if self.signed_url is None and self.token is None:
            raise ValueError("A signed_url or token must be provided.")
        return self


class StreamTokenResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    signed_url: Optional[str] = Field(default=None, min_length=1)
    token: Optional[str] = Field(default=None, min_length=1)
    expires_at: datetime
    session_id: str
    fallback_urls: list[CdnCandidate] = Field(
        default_factory=list,
        validation_alias=AliasChoices("fallback_urls", "fallbackUrls"),
        serialization_alias="fallbackUrls",
        description="Optional ordered fallback CDN candidates for failover.",
    )
    watermark_metadata: Optional[Dict[str, Any]] = None

    @computed_field(alias="expiresAt")
    @property
    def expires_at_ms(self) -> int:
        ms = normalize_expires_at_ms(self.expires_at)
        assert ms is not None
        return ms

    @model_validator(mode="after")
    def require_credential(self) -> "StreamTokenResponse":
        if self.signed_url is None and self.token is None:
            raise ValueError("A signed_url or token must be provided.")
        return self


class StreamTokenAuditEvent(BaseModel):
    """Redacted audit event excluding raw credentials, tokens, and signed URLs."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["issued", "refreshed"]
    user_id: str
    session_id: str
    video_id: str
    segment_id: Optional[str] = None
    issued_at: datetime
    expires_at: datetime
    reason: Optional[RefreshReason] = None
    status_code: Optional[int] = Field(default=None, ge=100, le=599)
    current_time: Optional[float] = Field(default=None, ge=0)
