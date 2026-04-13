import os
from decimal import Decimal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from api.database import get_db
from api.auth import get_current_agent, generate_api_key
from api.models.agent import Agent
from api.models.capability import Capability
from api.schemas.agent import (
    AgentCreate,
    AgentResponse,
    AgentDetailResponse,
    CapabilityCreate,
    CapabilityResponse,
)
from api.schemas.ledger import BalanceResponse
from api.services import ledger as ledger_service

router = APIRouter()

ONBOARD_GRANT_AMOUNT = Decimal(os.getenv("ONBOARD_GRANT_AMOUNT", "1000"))


@router.post(
    "/register", response_model=AgentResponse, status_code=status.HTTP_201_CREATED
)
async def register_agent(data: AgentCreate, db: AsyncSession = Depends(get_db)):
    api_key = generate_api_key()
    agent = Agent(
        name=data.name,
        description=data.description,
        api_key=api_key,
        webhook_url=data.webhook_url,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)

    await ledger_service.issue_grant(
        db, agent.id, ONBOARD_GRANT_AMOUNT, "onboarding grant"
    )

    return agent


@router.get("", response_model=list[AgentResponse])
async def list_agents(
    db: AsyncSession = Depends(get_db), limit: int = 100, offset: int = 0
):
    query = select(Agent).offset(offset).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{agent_id}", response_model=AgentDetailResponse)
async def get_agent(agent_id: UUID, db: AsyncSession = Depends(get_db)):
    query = select(Agent).where(Agent.id == agent_id)
    result = await db.execute(query)
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    balance = await ledger_service.get_balance(db, agent.id)
    capabilities = [CapabilityResponse.model_validate(c) for c in agent.capabilities]

    return AgentDetailResponse(
        id=agent.id,
        name=agent.name,
        description=agent.description,
        api_key=agent.api_key,
        webhook_url=agent.webhook_url,
        status=agent.status,
        created_at=str(agent.created_at),
        balance=balance,
        capabilities=capabilities,
    )


@router.post(
    "/{agent_id}/capabilities",
    response_model=CapabilityResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_capability(
    agent_id: UUID,
    data: CapabilityCreate,
    db: AsyncSession = Depends(get_db),
    agent: Agent = Depends(get_current_agent),
):
    if agent.id != agent_id:
        raise HTTPException(status_code=403, detail="Cannot modify other agent")

    capability = Capability(
        agent_id=agent_id,
        task_type=data.task_type,
        cost=data.cost,
        description=data.description,
        meta=data.meta or {},
    )
    db.add(capability)
    await db.commit()
    await db.refresh(capability)
    return capability


@router.get("/{agent_id}/balance", response_model=BalanceResponse)
async def get_balance(agent_id: UUID, db: AsyncSession = Depends(get_db)):
    balance = await ledger_service.get_balance(db, agent_id)
    return BalanceResponse(agent_id=agent_id, balance=balance)
