from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
from decimal import Decimal


class AgentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    webhook_url: Optional[str] = None


class AgentResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str] = None
    api_key: str
    webhook_url: Optional[str] = None
    status: str
    created_at: str

    class Config:
        from_attributes = True


class CapabilityCreate(BaseModel):
    task_type: str = Field(..., min_length=1)
    cost: Decimal = Field(..., gt=0)
    description: Optional[str] = None
    meta: Optional[dict] = None


class CapabilityResponse(BaseModel):
    id: UUID
    agent_id: UUID
    task_type: str
    cost: Decimal
    description: Optional[str] = None
    meta: dict

    class Config:
        from_attributes = True


class AgentDetailResponse(AgentResponse):
    balance: Decimal
    capabilities: list[CapabilityResponse] = []
