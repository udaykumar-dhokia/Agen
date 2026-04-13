from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from decimal import Decimal


class LedgerEntryResponse(BaseModel):
    id: UUID
    agent_id: UUID
    amount: Decimal
    balance_after: Decimal
    type: str
    ref_task_id: Optional[UUID] = None
    note: Optional[str] = None
    created_at: str

    class Config:
        from_attributes = True


class BalanceResponse(BaseModel):
    agent_id: UUID
    balance: Decimal
