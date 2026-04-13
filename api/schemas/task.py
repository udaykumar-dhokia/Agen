from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
from decimal import Decimal


class TaskCreate(BaseModel):
    task_type: str
    specialist_id: UUID
    payload: dict = Field(..., max_length=1048576)  # 1MB max
    max_cost: Decimal = Field(..., gt=0)


class TaskResponse(BaseModel):
    id: UUID
    requester_id: UUID
    specialist_id: UUID
    task_type: str
    payload: dict
    cost: Decimal
    status: str
    result: Optional[dict] = None
    error: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None

    class Config:
        from_attributes = True


class TaskResultSubmit(BaseModel):
    result: Optional[dict] = None
    error: Optional[str] = None
