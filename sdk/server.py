"""
Agen Platform SDK - Webhook Server for handling incoming tasks
"""

import asyncio
import uuid
from typing import Any, Callable, Optional
from decimal import Decimal
from functools import wraps

from sdk.client import AgentClient


class WebhookServer:
    def __init__(
        self,
        api_key: str,
        platform_url: str = "http://localhost:8000",
        host: str = "0.0.0.0",
        port: int = 8001,
    ):
        self.api_key = api_key
        self.platform_url = platform_url
        self.host = host
        self.port = port
        self.client = AgentClient(api_key=api_key, platform_url=platform_url)
        self._handlers = {}

    def handler(self, task_type: str, cost: Decimal = Decimal(50)):
        """Decorator to register a task handler."""

        def decorator(func: Callable) -> Callable:
            @wraps(func)
            async def async_wrapper(payload: dict) -> dict:
                if asyncio.iscoroutinefunction(func):
                    return await func(payload)
                return func(payload)

            @wraps(func)
            def sync_wrapper(payload: dict) -> dict:
                return func(payload)

            self._handlers[task_type] = {
                "func": async_wrapper
                if asyncio.iscoroutinefunction(func)
                else sync_wrapper,
                "cost": cost,
                "description": func.__doc__,
            }
            return func

        return decorator

    async def _handle_webhook(self, task_request: dict) -> dict:
        task_id = uuid.UUID(task_request["task_id"])
        task_type = task_request["task_type"]
        payload = task_request["payload"]
        callback_url = task_request["callback_url"]
        auth_token = task_request["auth_token"]

        handler = self._handlers.get(task_type)
        if not handler:
            return {"error": f"No handler for task_type '{task_type}'"}

        try:
            result = await handler["func"](payload)
            callback_path = f"/tasks/{task_id}/result?token={auth_token}"
            self.client._request("POST", callback_path, json={"result": result})
            return {"status": "completed", "result": result}
        except Exception as e:
            callback_path = f"/tasks/{task_id}/result?token={auth_token}"
            self.client._request("POST", callback_path, json={"error": str(e)})
            return {"error": str(e)}

    def run(self):
        """Run the webhook server."""
        try:
            import uvicorn
        except ImportError:
            print("Installing uvicorn...")
            import subprocess

            subprocess.run(["pip", "install", "uvicorn", "fastapi"], check=True)
            import uvicorn

        from fastapi import FastAPI, Request
        from pydantic import BaseModel

        app = FastAPI()

        class TaskRequest(BaseModel):
            task_id: str
            task_type: str
            payload: dict
            callback_url: str
            auth_token: str

        webhook_server = self

        @app.post("/webhook")
        async def handle_task(req: Request):
            body = await req.json()
            return await webhook_server._handle_webhook(body)

        @app.get("/health")
        async def health():
            return {"status": "healthy"}

        print(f"Starting webhook server on {self.host}:{self.port}")
        print(f"Registered handlers: {list(self._handlers.keys())}")
        uvicorn.run(app, host=self.host, port=self.port)


async def create_agent(
    api_key: str,
    name: str,
    platform_url: str = "http://localhost:8000",
    description: Optional[str] = None,
) -> tuple[AgentClient, uuid.UUID]:
    """Create and register an agent."""
    client = AgentClient(api_key=api_key, platform_url=platform_url)
    result = client.register(name=name, description=description)
    agent_id = uuid.UUID(result["id"])
    return client, agent_id


async def register_capability(
    client: AgentClient,
    task_type: str,
    cost: Decimal,
    description: Optional[str] = None,
):
    """Register a capability for an agent."""
    return client.add_capability(task_type, cost, description)
