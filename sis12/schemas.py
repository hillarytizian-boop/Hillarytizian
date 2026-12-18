from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4
from pydantic import BaseModel, Field, ConfigDict

class Evidence(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1, max_length=10000)
    source: str = Field(default='', max_length=1000)

class TaskRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    objective: str = Field(min_length=1, max_length=8000)
    evidence: list[Evidence] = Field(default_factory=list, max_length=30)
    specialists: list[str] | None = Field(default=None, max_length=10)
    deadline_seconds: int = Field(default=120, ge=5, le=600)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)

class AgentOutput(BaseModel):
    summary: str = Field(min_length=1, max_length=10000)
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    evidence_ids: list[str] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=30)
    limitations: list[str] = Field(default_factory=list, max_length=30)
    recommendation: Literal['BUY','SELL','HOLD','ABSTAIN','NONE'] = 'NONE'

class Route(BaseModel):
    specialists: list[str] = Field(min_length=1, max_length=8)
    rationale: str = Field(max_length=2000)

class Message(BaseModel):
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    task_id: str
    sender: str
    recipient: str
    message_type: Literal['FINDING','REVIEW_REQUEST','REVIEW','REVISION_REQUEST','REVISION']
    payload: dict[str, Any]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
