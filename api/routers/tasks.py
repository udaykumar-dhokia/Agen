import secrets
from datetime import datetime
from uuid import UUID
import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from api.database import get_db
from api.auth import get_current_agent
from api.models.agent import Agent
from api.models.capability import Capability
from api.models.task import Task
from api.schemas.task import TaskCreate, TaskResponse, TaskResultSubmit
from api.services import ledger as ledger_service
from api.services.task_runner import dispatch_webhook, WebhookTimeoutError, WebhookError

router = APIRouter()


def require_task_token(task: Task, token: str | None) -> Task:
    if not token or token != getattr(task, "_task_token", None):
        raise HTTPException(status_code=401, detail="Invalid task token")
    return task


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    data: TaskCreate,
    db: AsyncSession = Depends(get_db),
    agent: Agent = Depends(get_current_agent),
):
    query = select(Capability).where(
        and_(
            Capability.agent_id == data.specialist_id,
            Capability.task_type == data.task_type,
        )
    )
    result = await db.execute(query)
    capability = result.scalar_one_or_none()

    if not capability:
        raise HTTPException(
            status_code=404,
            detail=f"Specialist does not support task type '{data.task_type}'",
        )

    if data.max_cost < capability.cost:
        raise HTTPException(
            status_code=400, detail=f"max_cost must be at least {capability.cost}"
        )

    task = Task(
        requester_id=agent.id,
        specialist_id=data.specialist_id,
        task_type=data.task_type,
        payload=data.payload,
        cost=capability.cost,
        status="pending",
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    try:
        await ledger_service.escrow(db, agent.id, capability.cost, task.id)
    except ledger_service.InsufficientFundsError as e:
        task.status = "failed"
        task.error = str(e)
        await db.commit()
        raise HTTPException(status_code=402, detail=str(e))

    task.status = "escrowed"
    await db.commit()

    query = select(Agent).where(Agent.id == data.specialist_id)
    result = await db.execute(query)
    specialist = result.scalar_one()

    if not specialist.webhook_url:
        await ledger_service.release_escrow(db, agent.id, capability.cost, task.id)
        task.status = "running"
        await db.commit()
        return task

    try:
        task_token = await dispatch_webhook(task, specialist.webhook_url)
        task.status = "running"
        task._task_token = task_token
    except WebhookError as e:
        await ledger_service.refund_escrow(db, agent.id, capability.cost, task.id)
        task.status = "failed"
        task.error = str(e)

    await db.commit()
    return task


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(task_id: UUID, db: AsyncSession = Depends(get_db)):
    query = select(Task).where(Task.id == task_id)
    result = await db.execute(query)
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return task


@router.post("/{task_id}/result", response_model=TaskResponse)
async def submit_task_result(
    task_id: UUID,
    data: TaskResultSubmit,
    token: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    query = select(Task).where(Task.id == task_id)
    result = await db.execute(query)
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status not in ("escrowed", "running"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot submit result for task in status '{task.status}'",
        )
    token_valid = getattr(task, "_task_token", None) == token
    if not token_valid:
        raise HTTPException(status_code=401, detail="Invalid task token")

    if data.error:
        task.status = "failed"
        task.error = data.error
        await ledger_service.refund_escrow(db, task.requester_id, task.cost, task.id)
    else:
        task.status = "completed"
        task.result = data.result
        task.completed_at = datetime.utcnow()
        await ledger_service.settle(
            db, task.requester_id, task.specialist_id, task.cost, task.id
        )

    await db.commit()
    await db.refresh(task)
    return task


@router.get("/{task_id}/callback", response_model=TaskResponse)
async def task_callback(
    task_id: UUID,
    token: str = Query(...),
    result: dict | None = None,
    error: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Task).where(Task.id == task_id)
    result_db = await db.execute(query)
    task = result_db.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status not in ("escrowed", "running"):
        raise HTTPException(
            status_code=400, detail=f"Task already processed (status: {task.status})"
        )

    token_valid = getattr(task, "_task_token", None) == token
    if not token_valid:
        raise HTTPException(status_code=401, detail="Invalid task token")

    if error:
        task.status = "failed"
        task.error = error
        await ledger_service.refund_escrow(db, task.requester_id, task.cost, task.id)
    else:
        task.status = "completed"
        task.result = result
        task.completed_at = datetime.utcnow()
        await ledger_service.settle(
            db, task.requester_id, task.specialist_id, task.cost, task.id
        )

    await db.commit()
    await db.refresh(task)
    return task
