from sqlmodel import SQLModel

class TokenData(SQLModel):
    """Pydantic model for validating the token payload data"""
    username : str | None = None