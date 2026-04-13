import uuid
from sqlalchemy import Column, String, Text, Numeric, DateTime, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from api.database import Base


class Task(Base):
    __tablename__ = "tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requester_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    specialist_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    task_type = Column(String, nullable=False)
    payload = Column(JSONB, nullable=False)
    cost = Column(Numeric(12, 4), nullable=False)
    status = Column(
        String, default="pending"
    )  # pending | escrowed | running | completed | failed | refunded
    result = Column(JSONB)
    error = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=text("now()"))
    completed_at = Column(DateTime(timezone=True))

    requester = relationship(
        "Agent", foreign_keys=[requester_id], back_populates="requested_tasks"
    )
    specialist = relationship(
        "Agent", foreign_keys=[specialist_id], back_populates="specialist_tasks"
    )
