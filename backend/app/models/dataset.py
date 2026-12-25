from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON
from sqlalchemy.sql import func

from app.core.database import Base


class Dataset(Base):
    """Uploaded historical/public CSV datasets -- §51. Never presented as real-time."""
    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    source_description = Column(String(255), nullable=False)
    file_path = Column(String(255))
    row_count = Column(Integer)
    column_report = Column(JSON)
    uploaded_by = Column(Integer, ForeignKey("users.id"))
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())
