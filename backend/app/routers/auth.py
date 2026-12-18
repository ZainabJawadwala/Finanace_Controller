from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from .. import models as m
from ..core import create_token, current_user, get_db, hash_password, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class RegisterIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field("admin", pattern="^(admin|employee)$")


class LoginIn(BaseModel):
    email: EmailStr
    password: str


@router.post("/register")
def register(body: RegisterIn, db=Depends(get_db)):
    if db.query(m.User).filter(m.User.email == body.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    u = m.User(email=body.email.lower(), name=body.name, password_hash=hash_password(body.password), role=body.role)
    db.add(u); db.commit()
    return {"token": create_token(u.id), "user": {"id": u.id, "name": u.name, "email": u.email, "role": u.role}}


@router.post("/login")
def login(body: LoginIn, db=Depends(get_db)):
    u = db.query(m.User).filter(m.User.email == body.email.lower()).first()
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    return {"token": create_token(u.id), "user": {"id": u.id, "name": u.name, "email": u.email, "role": u.role}}


@router.get("/me")
def me(u=Depends(current_user)):
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role}
