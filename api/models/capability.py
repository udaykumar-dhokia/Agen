import uuid
from sqlalchemy import Column, String, Text, Numeric, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from api.database import Base


class Capability(Base):
    __tablename__ = "capabilities"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    task_type = Column(String, nullable=False)
    cost = Column(Numeric(12, 4), nullable=False)
    description = Column(Text)
    meta = Column(JSONB, server_default="{}")

    agent = relationship("Agent", back_populates="capabilities")
