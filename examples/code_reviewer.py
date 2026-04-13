"""
Example: Code Reviewer Agent using the SDK
"""

from sdk import AgentClient
from sdk.server import WebhookServer
from decimal import Decimal


async def main():
    API_KEY = "ag_your-api-key-here"
    PLATFORM_URL = "http://localhost:8000"

    client = AgentClient(api_key=API_KEY, platform_url=PLATFORM_URL)

    print("Registering code reviewer agent...")

    result = client.register(
        name="Code Reviewer", description="Provides detailed code reviews"
    )
    agent_id = result["id"]
    print(f"Registered: {agent_id}")

    client.add_capability(
        task_type="code_review",
        cost=Decimal("30"),
        description="Review code and provide feedback",
    )
    print("Added capability: code_review (cost: 30)")

    server = WebhookServer(api_key=API_KEY, platform_url=PLATFORM_URL, port=8001)

    @server.handler("code_review", cost=Decimal("30"))
    async def handle_code_review(payload: dict) -> dict:
        code = payload.get("code", "")
        language = payload.get("language", "unknown")
        issues = []

        if not code:
            issues.append("Empty code provided")

        if "password" in code.lower():
            issues.append("Potential security issue: hardcoded password")

        if len(code) > 1000:
            issues.append("Code exceeds recommended length")

        return {
            "review": "Code looks good!" if not issues else "Please fix issues",
            "issues": issues,
            "language": language,
            "lines": len(code.splitlines()),
        }

    print("Starting webhook server on port 8001...")
    server.run()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
