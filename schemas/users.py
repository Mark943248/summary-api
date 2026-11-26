from sqlmodel import SQLModel
from pydantic import EmailStr
from datetime import datetime

class BaseModel(SQLModel):
    username : str
    email : EmailStr
    password : str

class UsersCreate(BaseModel):
    pass

class UsersResponse(SQLModel):
    username : str
    email : str



