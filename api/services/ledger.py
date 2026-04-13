from decimal import Decimal
from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from api.models.ledger import LedgerEntry
from api.models.agent import Agent


class InsufficientFundsError(Exception):
    pass


async def get_balance(db: AsyncSession, agent_id: UUID) -> Decimal:
    query = select(func.coalesce(func.sum(LedgerEntry.amount), Decimal(0))).where(
        LedgerEntry.agent_id == agent_id
    )
    result = await db.execute(query)
    balance = result.scalar()
    return Decimal(str(balance)) if balance else Decimal(0)


async def issue_grant(
    db: AsyncSession, agent_id: UUID, amount: Decimal, note: str = "onboarding grant"
):
    current_balance = await get_balance(db, agent_id)
    new_balance = current_balance + amount

    entry = LedgerEntry(
        agent_id=agent_id,
        amount=amount,
        balance_after=new_balance,
        type="onboard_grant",
        note=note,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def escrow(
    db: AsyncSession, agent_id: UUID, amount: Decimal, task_id: UUID
) -> LedgerEntry:
    current_balance = await get_balance(db, agent_id)
    if current_balance < amount:
        raise InsufficientFundsError(
            f"Insufficient funds: {current_balance} < {amount}"
        )

    new_balance = current_balance - amount

    entry = LedgerEntry(
        agent_id=agent_id,
        amount=-amount,
        balance_after=new_balance,
        type="escrow",
        ref_task_id=task_id,
        note=f"ESCROW for task {task_id}",
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def settle(
    db: AsyncSession,
    requester_id: UUID,
    specialist_id: UUID,
    amount: Decimal,
    task_id: UUID,
) -> tuple[LedgerEntry, LedgerEntry]:
    req_balance = await get_balance(db, requester_id)
    spec_balance = await get_balance(db, specialist_id)

    new_req_balance = req_balance - amount
    new_spec_balance = spec_balance + amount

    req_entry = LedgerEntry(
        agent_id=requester_id,
        amount=-amount,
        balance_after=new_req_balance,
        type="settle",
        ref_task_id=task_id,
        note=f"SETTLE for task {task_id}",
    )

    spec_entry = LedgerEntry(
        agent_id=specialist_id,
        amount=amount,
        balance_after=new_spec_balance,
        type="settle",
        ref_task_id=task_id,
        note=f"SETTLE for task {task_id}",
    )

    db.add(req_entry)
    db.add(spec_entry)
    await db.commit()
    return req_entry, spec_entry


async def refund_escrow(
    db: AsyncSession, agent_id: UUID, amount: Decimal, task_id: UUID
) -> LedgerEntry:
    current_balance = await get_balance(db, agent_id)
    new_balance = current_balance + amount

    entry = LedgerEntry(
        agent_id=agent_id,
        amount=amount,
        balance_after=new_balance,
        type="refund",
        ref_task_id=task_id,
        note=f"REFUND for task {task_id}",
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def release_escrow(
    db: AsyncSession, agent_id: UUID, amount: Decimal, task_id: UUID
) -> LedgerEntry:
    current_balance = await get_balance(db, agent_id)
    new_balance = current_balance + amount

    entry = LedgerEntry(
        agent_id=agent_id,
        amount=amount,
        balance_after=new_balance,
        type="release",
        ref_task_id=task_id,
        note=f"RELEASE escrow for task {task_id}",
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry
