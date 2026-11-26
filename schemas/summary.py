from sqlmodel import SQLModel, Field
from enum import Enum

class SummaryFormat(str, Enum):
    """Enum for the summary format"""
    BULLETS = "bullets"
    BRIEF = "brief"
    EXECUTIVE = "executive"

class SummaryCreate(SQLModel):
    """Pydantic model that validates request data"""
    text : str = Field(min_length=1, max_length=1500)
    style : SummaryFormat = Field(
        default=SummaryFormat.BRIEF,
        description="Output format for the summary"
    )
    max_words : int | None = Field(default=None, ge=20, le=1000)

class SummaryResponse(SQLModel):
    summary_id : int
    title : str
    summary : str
    word_count : int

class SummaryUpdate(SQLModel):
    title : str | None = Field(default=None, min_length=1, max_length=200)
    text : str | None = Field(default=None, min_length=1)
    style : SummaryFormat | None = Field(default=None, min_length=1)
    max_words : int | None = Field(default=None)

