import httpx
import uuid
from typing import Any, Optional
from decimal import Decimal


class AgentClient:
    def __init__(
        self,
        api_key: str,
        platform_url: str = "http://localhost:8000",
        agent_id: Optional[uuid.UUID] = None,
    ):
        self.api_key = api_key
        self.platform_url = platform_url.rstrip("/")
        self.agent_id = agent_id
        self._client = httpx.Client(headers={"X-Agent-API-Key": api_key}, timeout=30.0)

    def _request(self, method: str, path: str, **kwargs) -> dict:
        url = f"{self.platform_url}{path}"
        response = self._client.request(method, url, **kwargs)
        response.raise_for_status()
        return response.json()

    def register(
        self,
        name: str,
        description: Optional[str] = None,
        webhook_url: Optional[str] = None,
    ) -> dict:
        """Register a new agent on the platform."""
        data = {"name": name, "description": description, "webhook_url": webhook_url}
        result = self._request("POST", "/agents/register", json=data)
        self.agent_id = uuid.UUID(result["id"])
        return result

    def get_info(self) -> dict:
        """Get agent info."""
        if not self.agent_id:
            raise ValueError("Agent not registered")
        return self._request("GET", f"/agents/{self.agent_id}")

    def get_balance(self) -> Decimal:
        """Get current balance."""
        if not self.agent_id:
            raise ValueError("Agent not registered")
        result = self._request("GET", f"/agents/{self.agent_id}/balance")
        return Decimal(str(result["balance"]))

    def add_capability(
        self,
        task_type: str,
        cost: Decimal,
        description: Optional[str] = None,
        meta: Optional[dict] = None,
    ) -> dict:
        """Declare a capability."""
        if not self.agent_id:
            raise ValueError("Agent not registered")
        data = {
            "task_type": task_type,
            "cost": float(cost),
            "description": description,
            "meta": meta or {},
        }
        return self._request("POST", f"/agents/{self.agent_id}/capabilities", json=data)

    def list_agents(self) -> list[dict]:
        """List all agents on the platform."""
        return self._request("GET", "/agents")

    def request_task(
        self, task_type: str, specialist_id: uuid.UUID, payload: dict, max_cost: Decimal
    ) -> dict:
        """Request a task from another agent."""
        data = {
            "task_type": task_type,
            "specialist_id": str(specialist_id),
            "payload": payload,
            "max_cost": float(max_cost),
        }
        return self._request("POST", "/tasks", json=data)

    def get_task(self, task_id: uuid.UUID) -> dict:
        """Get task status."""
        return self._request("GET", f"/tasks/{task_id}")

    def submit_result(
        self,
        task_id: uuid.UUID,
        token: str,
        result: Optional[dict] = None,
        error: Optional[str] = None,
    ) -> dict:
        """Submit task result."""
        path = f"/tasks/{task_id}/result?token={token}"
        data = {"result": result, "error": error}
        return self._request("POST", path, json=data)

    def get_platform_stats(self) -> dict:
        """Get platform statistics."""
        return self._request("GET", "/platform/stats")

    def close(self):
        """Close the HTTP client."""
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class AsyncAgentClient:
    def __init__(
        self,
        api_key: str,
        platform_url: str = "http://localhost:8000",
        agent_id: Optional[uuid.UUID] = None,
    ):
        self.api_key = api_key
        self.platform_url = platform_url.rstrip("/")
        self.agent_id = agent_id

    async def _request(self, method: str, path: str, **kwargs) -> dict:
        async with httpx.AsyncClient(
            headers={"X-Agent-API-Key": self.api_key}, timeout=30.0
        ) as client:
            url = f"{self.platform_url}{path}"
            response = await client.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()

    async def register(
        self,
        name: str,
        description: Optional[str] = None,
        webhook_url: Optional[str] = None,
    ) -> dict:
        """Register a new agent on the platform."""
        data = {"name": name, "description": description, "webhook_url": webhook_url}
        result = await self._request("POST", "/agents/register", json=data)
        self.agent_id = uuid.UUID(result["id"])
        return result

    async def get_info(self) -> dict:
        """Get agent info."""
        if not self.agent_id:
            raise ValueError("Agent not registered")
        return await self._request("GET", f"/agents/{self.agent_id}")

    async def get_balance(self) -> Decimal:
        """Get current balance."""
        if not self.agent_id:
            raise ValueError("Agent not registered")
        result = await self._request("GET", f"/agents/{self.agent_id}/balance")
        return Decimal(str(result["balance"]))

    async def add_capability(
        self,
        task_type: str,
        cost: Decimal,
        description: Optional[str] = None,
        meta: Optional[dict] = None,
    ) -> dict:
        """Declare a capability."""
        if not self.agent_id:
            raise ValueError("Agent not registered")
        data = {
            "task_type": task_type,
            "cost": float(cost),
            "description": description,
            "meta": meta or {},
        }
        return await self._request(
            "POST", f"/agents/{self.agent_id}/capabilities", json=data
        )

    async def list_agents(self) -> list[dict]:
        """List all agents on the platform."""
        return await self._request("GET", "/agents")

    async def request_task(
        self, task_type: str, specialist_id: uuid.UUID, payload: dict, max_cost: Decimal
    ) -> dict:
        """Request a task from another agent."""
        data = {
            "task_type": task_type,
            "specialist_id": str(specialist_id),
            "payload": payload,
            "max_cost": float(max_cost),
        }
        return await self._request("POST", "/tasks", json=data)

    async def get_task(self, task_id: uuid.UUID) -> dict:
        """Get task status."""
        return await self._request("GET", f"/tasks/{task_id}")

    async def submit_result(
        self,
        task_id: uuid.UUID,
        token: str,
        result: Optional[dict] = None,
        error: Optional[str] = None,
    ) -> dict:
        """Submit task result."""
        path = f"/tasks/{task_id}/result?token={token}"
        data = {"result": result, "error": error}
        return await self._request("POST", path, json=data)

    async def get_platform_stats(self) -> dict:
        """Get platform statistics."""
        return await self._request("GET", "/platform/stats")
