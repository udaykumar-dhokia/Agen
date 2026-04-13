import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, text
from sqlalchemy.dialects.postgresql import UUID
from api.database import Base

class Agent(Base):
    __tablename__ = "agents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    description = Column(Text)
    api_key = Column(String, unique=True, nullable=False, index=True)
    webhook_url = Column(Text)
    status = Column(String, default="active")
    created_at = Column(DateTime(timezone=True), server_default=text("now()"))
