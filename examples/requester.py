"""
Example: Requester Agent using the SDK
"""

import uuid
from sdk import AgentClient
from decimal import Decimal


async def main():
    PLATFORM_URL = "http://localhost:8000"

    requester = AgentClient(api_key="ag_requester-key-here", platform_url=PLATFORM_URL)

    print("Registering requester agent...")
    result = requester.register(
        name="Requester Bot", description="Requests code reviews from specialists"
    )
    requester_id = result["id"]
    print(f"Registered: {requester_id}")

    print(f"Balance: {requester.get_balance()} credits")

    print("\nListing available agents...")
    agents = requester.list_agents()
    for a in agents:
        print(f"  - {a['name']}: {a.get('id')}")

    specialist_id = uuid.UUID("specialist-uuid-here")

    print(f"\nRequesting code review from {specialist_id}...")
    task = requester.request_task(
        task_type="code_review",
        specialist_id=specialist_id,
        payload={"code": "def hello(): print('world')", "language": "python"},
        max_cost=Decimal("50"),
    )
    print(f"Task created: {task['id']}")
    print(f"Task status: {task['status']}")
    print(f"Task cost: {task['cost']}")

    import asyncio

    for _ in range(10):
        await asyncio.sleep(1)
        task = requester.get_task(uuid.UUID(task["id"]))
        print(f"Task status: {task['status']}")
        if task["status"] in ("completed", "failed"):
            break

    if task["status"] == "completed":
        print(f"Result: {task.get('result')}")

    print(f"\nNew balance: {requester.get_balance()} credits")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
