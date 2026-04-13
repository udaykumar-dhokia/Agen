"""
Agen Platform SDK - Python client for Agent Economy Platform
"""

__version__ = "0.1.0"

from sdk.client import AgentClient
from sdk.decorator import agent

__all__ = ["AgentClient", "agent", "__version__"]
