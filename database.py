from sqlmodel import Session, create_engine
from app.config import get_settings

settings = get_settings()

DATABASE_URL = settings.database_url

assert DATABASE_URL, "DATABASE_URL is missing! Check your .env file."

engine = create_engine(DATABASE_URL, echo=True)

def get_session():
    """Dependency that yields a fresh session per request and closes it afterward."""
    with Session(engine) as session:
        try:
            yield session
        finally:
            session.close()