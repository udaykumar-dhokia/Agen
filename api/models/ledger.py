import uuid
from sqlalchemy import Column, String, Text, Numeric, DateTime, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from api.database import Base


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    amount = Column(Numeric(12, 4), nullable=False)
    balance_after = Column(Numeric(12, 4), nullable=False)
    type = Column(
        String, nullable=False
    )  # onboard_grant | escrow | release | settle | refund
    ref_task_id = Column(UUID(as_uuid=True))
    note = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=text("now()"))

    agent = relationship("Agent", back_populates="ledger_entries")
