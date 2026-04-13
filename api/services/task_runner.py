import httpx
import secrets
from uuid import UUID
from api.models.task import Task


async def dispatch_webhook(task: Task, specialist_webhook_url: str) -> str:
    task_token = secrets.token_urlsafe(16)

    callback_url = f"/tasks/{task.id}/result?token={task_token}"

    payload = {
        "task_id": str(task.id),
        "task_type": task.task_type,
        "payload": task.payload,
        "callback_url": callback_url,
        "auth_token": task_token,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(specialist_webhook_url, json=payload)
            response.raise_for_status()
        except httpx.TimeoutException:
            raise WebhookTimeoutError(f"Webhook timed out for task {task.id}")
        except httpx.HTTPStatusError as e:
            raise WebhookError(f"Webhook failed: {e}")

    return task_token


class WebhookTimeoutError(Exception):
    pass


class WebhookError(Exception):
    pass
