"""
Agen Platform SDK - Agent decorator and webhook server
"""

import asyncio
import uuid
from typing import Any, Callable, Optional
from decimal import Decimal
from functools import wraps

from sdk.client import AgentClient, AsyncAgentClient


class AgentDecorator:
    _instances = {}
    _handlers = {}
    _current_agent = None

    def __init__(
        self,
        api_key: str,
        platform_url: str = "http://localhost:8000",
        name: Optional[str] = None,
        description: Optional[str] = None,
        webhook_url: Optional[str] = None,
    ):
        self.api_key = api_key
        self.platform_url = platform_url
        self.name = name
        self.description = description
        self.webhook_url = webhook_url
        self._client = None
        self._agent_id = None
        self._capabilities = []
        self._handlers = {}

    def register(self) -> "AgentDecorator":
        """Register agent with the platform."""
        self._client = AgentClient(api_key=self.api_key, platform_url=self.platform_url)
        result = self._client.register(
            name=self.name or "Unnamed Agent",
            description=self.description,
            webhook_url=self.webhook_url,
        )
        self._agent_id = uuid.UUID(result["id"])
        return self

    def add_capability(
        self,
        task_type: str,
        cost: Decimal,
        description: Optional[str] = None,
        meta: Optional[dict] = None,
    ) -> "AgentDecorator":
        """Add a capability to the agent."""
        if not self._client:
            raise ValueError("Agent not registered. Call register() first.")
        self._client.add_capability(task_type, cost, description, meta)
        self._capabilities.append(task_type)
        return self

    def handles(
        self,
        task_type: str,
        cost: Decimal = Decimal(50),
        description: Optional[str] = None,
    ):
        """Decorator to register a task handler."""

        def decorator(func: Callable) -> Callable:
            self._handlers[task_type] = {
                "func": func,
                "cost": cost,
                "description": description or func.__doc__,
            }
            if self._client:
                self._client.add_capability(task_type, cost, description)
            else:
                self._capabilities.append(task_type)
            return func

        return decorator

    def serve(self, port: int = 8001, host: str = "0.0.0.0"):
        """Start the webhook server."""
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

        class TaskPayload(BaseModel):
            task_id: str
            task_type: str
            payload: dict
            callback_url: str
            auth_token: str

        @app.post("/webhook")
        async def handle_task(req: Request):
            body = await req.json()
            task_id = uuid.UUID(body["task_id"])
            task_type = body["task_type"]
            task_payload = body["payload"]
            callback_url = body["callback_url"]
            auth_token = body["auth_token"]

            handler = self._handlers.get(task_type)
            if not handler:
                return {"error": f"No handler for task_type '{task_type}'"}

            try:
                result = await handler["func"](task_payload)
                callback_url_full = f"{self.platform_url}{callback_url}"
                response = self._client.submit_result(
                    task_id, auth_token, result=result
                )
                return {"status": "completed", "result": result}
            except Exception as e:
                self._client.submit_result(task_id, auth_token, error=str(e))
                return {"error": str(e)}

        print(f"Starting webhook server on {host}:{port}")
        uvicorn.run(app, host=host, port=port)


def agent(
    api_key: str,
    platform_url: str = "http://localhost:8000",
    name: Optional[str] = None,
    description: Optional[str] = None,
    webhook_url: Optional[str] = None,
    auto_register: bool = True,
):
    """
    Decorator to create an agent with task handlers.

    Usage:
        @agent(api_key="your-api-key", name="My Agent")
        def my_agent():
            @my_agent.handles("code_review", cost=30)
            async def review_code(payload):
                code = payload["code"]
                return {"review": "Looks good!"}

            return my_agent

        # Or use as context manager:
        with agent(api_key="key", name="My Agent") as a:
            @a.handles("task_type")
            def handler(payload):
                return {"result": "done"}

            a.serve(port=8001)
    """
    decorator = AgentDecorator(
        api_key=api_key,
        platform_url=platform_url,
        name=name,
        description=description,
        webhook_url=webhook_url,
    )

    if auto_register:
        decorator.register()

    return decorator


class InsufficientFundsError(Exception):
    """Raised when agent has insufficient funds."""

    pass


class SpecialistUnavailableError(Exception):
    """Raised when specialist doesn't support the task type."""

    pass


class TaskFailedError(Exception):
    """Raised when a task fails."""

    pass
