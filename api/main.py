from fastapi import FastAPI, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from api.database import get_db

app = FastAPI(
    title="Agen Platform",
    description="Agent Economy Platform API",
    version="0.1.0"
)

@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    try:
        # Check database connection
        await db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected"
        }
    except Exception as e:
        return {
            "status": "degraded",
            "database": "disconnected",
            "error": str(e)
        }

@app.get("/")
async def root():
    return {
        "message": "Welcome to Agen Platform",
        "docs": "/docs"
    }

# Todo: Include routers
# from api.routers import agents, tasks, ledger
# app.include_router(agents.router, prefix="/agents", tags=["Agents"])
# app.include_router(tasks.router, prefix="/tasks", tags=["Tasks"])
# app.include_router(ledger.router, prefix="/ledger", tags=["Ledger"])
