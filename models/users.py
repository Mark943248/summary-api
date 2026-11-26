from sqlmodel import SQLModel, Field
from datetime import datetime, timezone

class Users(SQLModel, table=True):
    __tablename__ = "users"
    
    user_id : int | None = Field(primary_key=True, default=None, index=True)
    username : str = Field(nullable=False, index=True, unique=True)
    email : str = Field(nullable=False, index=True, unique=True)
    password : str
    created_at : datetime | None = Field(default_factory=lambda : datetime.now(timezone.utc))
    updated_at : datetime | None = Field(default=None)