from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field, model_validator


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
    user_id: str
    session_id: str
    video_id: str
    segment_id: Optional[str] = None
    ttl_seconds: int = Field(default=300, gt=0)


class StreamCredential(BaseModel):
    """Credential material returned by a provider-specific signer."""

    signed_url: Optional[str] = Field(default=None, min_length=1)
    token: Optional[str] = Field(default=None, min_length=1)
    watermark_metadata: Optional[Dict[str, Any]] = None

    @model_validator(mode="after")
    def require_credential(self) -> "StreamCredential":
        if self.signed_url is None and self.token is None:
            raise ValueError("A signed_url or token must be provided.")
        return self


class StreamTokenResponse(BaseModel):
    signed_url: Optional[str] = Field(default=None, min_length=1)
    token: Optional[str] = Field(default=None, min_length=1)
    expires_at: datetime
    session_id: str
    watermark_metadata: Optional[Dict[str, Any]] = None

    @model_validator(mode="after")
    def require_credential(self) -> "StreamTokenResponse":
        if self.signed_url is None and self.token is None:
            raise ValueError("A signed_url or token must be provided.")
        return self


class StreamTokenAuditEvent(BaseModel):
    action: Literal["issued", "refreshed"]
    user_id: str
    session_id: str
    video_id: str
    segment_id: Optional[str] = None
    issued_at: datetime
    expires_at: datetime
