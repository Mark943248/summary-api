from sqlmodel import SQLModel, Field
from datetime import datetime, timezone

class Summary(SQLModel, table=True):
    """ORM model for storing summaries"""
    __tablename__ = "summaries"

    summary_id : int | None = Field(primary_key=True, default=None, index=True)
    user_id : int | None = Field(foreign_key="users.user_id", ondelete='CASCADE')
    title : str = Field(index=True, nullable=False)
    summary : str
    style : str
    word_count : int
    created_at : datetime = Field(default_factory=lambda : datetime.now(timezone.utc))
    updated_at : datetime | None = Field(default=None)