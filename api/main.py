from fastapi import FastAPI, Depends, APIRouter
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text, select, func
from api.database import get_db, engine, Base
from api.models.agent import Agent
from api.models.task import Task
from api.models.ledger import LedgerEntry
from api.routers import agents, tasks, ledger

app = FastAPI(
    title="Agen Platform", description="Agent Economy Platform API", version="0.1.0"
)


@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "degraded", "database": "disconnected", "error": str(e)}


@app.get("/")
async def root():
    return {"message": "Welcome to Agen Platform", "docs": "/docs"}


@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


app.include_router(agents.router, prefix="/agents", tags=["Agents"])
app.include_router(tasks.router, prefix="/tasks", tags=["Tasks"])
app.include_router(ledger.router, prefix="/ledger", tags=["Ledger"])


@app.get("/platform/stats")
async def platform_stats(db: AsyncSession = Depends(get_db)):
    agent_count = await db.execute(select(func.count(Agent.id)))
    task_count = await db.execute(select(func.count(Task.id)))
    completed_count = await db.execute(
        select(func.count(Task.id)).where(Task.status == "completed")
    )
    total_credits = await db.execute(
        select(func.coalesce(func.sum(LedgerEntry.amount), 0))
    )

    return {
        "total_agents": agent_count.scalar() or 0,
        "total_tasks": task_count.scalar() or 0,
        "completed_tasks": completed_count.scalar() or 0,
        "total_credits_in_circulation": float(total_credits.scalar() or 0),
    }
