from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from api.database import get_db
from api.models.ledger import LedgerEntry
from api.schemas.ledger import LedgerEntryResponse
from api.services import ledger as ledger_service

router = APIRouter()


@router.get("/agents/{agent_id}/transactions", response_model=list[LedgerEntryResponse])
async def get_transactions(
    agent_id: UUID, db: AsyncSession = Depends(get_db), limit: int = 50, offset: int = 0
):
    query = (
        select(LedgerEntry)
        .where(LedgerEntry.agent_id == agent_id)
        .order_by(LedgerEntry.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/agents/{agent_id}/entries", response_model=list[LedgerEntryResponse])
async def get_ledger_entries(
    agent_id: UUID, db: AsyncSession = Depends(get_db), limit: int = 50, offset: int = 0
):
    balance = await ledger_service.get_balance(db, agent_id)
    query = (
        select(LedgerEntry)
        .where(LedgerEntry.agent_id == agent_id)
        .order_by(LedgerEntry.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(query)
    entries = result.scalars().all()
    return entries
