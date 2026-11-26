from fastapi import APIRouter, status, Depends, HTTPException, Request
from typing import Annotated
from sqlmodel import Session, select
from app.rate_limit import limiter
from app.security import get_password_hash, verify_password, create_access_token
from app.models.users import Users
from fastapi.security import OAuth2PasswordRequestForm
from app.schemas.users import UsersCreate, UsersResponse
from app.database import get_session
from sqlalchemy.exc import IntegrityError

router = APIRouter(
    prefix="/users",
    tags=['Users']
)

@router.post("/signup", status_code=status.HTTP_201_CREATED)
@limiter.limit("2/minute")
def create_user(request : Request,
                user: UsersCreate,
                session: Annotated[Session, Depends(get_session)]):

    user = Users.model_validate(user)
    hashed_password = get_password_hash(user.password)
    user.password = hashed_password
    try:
        session.add(user)
        session.commit()
        session.refresh(user)
    except IntegrityError as exc:
        session.rollback()
        print(f"An error has occurred: {exc}")
        raise HTTPException(
           status_code=status.HTTP_409_CONFLICT,  # 409 Conflict is the standard status code for duplicates
           detail="A user with this username or email already exists."
        )
    return {
        "message": "user created successfully login to verify",
    }

@router.post("/login")
@limiter.limit("2/minute")
def login(request: Request, users_data: Annotated[OAuth2PasswordRequestForm, Depends()],
          session: Annotated[Session, Depends(get_session)]):
    user = session.exec(select(Users).where(Users.username == users_data.username)).first()
    if not user or not verify_password(users_data.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid credentials"
        )

    token = create_access_token(data={"sub": user.username, "uid": user.user_id})

    return {
        "message": "User successfully logged in",
        "token": token
    }












