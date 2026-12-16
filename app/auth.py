from datetime import timedelta
from typing import Annotated, Literal
from uuid import uuid4

import jwt
from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import DB
from app.errors import APIError, errors
from app.models import AuthSession, Student, utcnow

router = APIRouter(prefix="/auth", tags=["Auth"], responses=errors(422))
bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")
passwords = PasswordHash.recommended()
# Match the password verification cost even when the email does not exist.
dummy_password_hash = passwords.hash(uuid4().hex)
ISSUER = "ma3aya"
ACCESS_TTL = timedelta(minutes=30)
REFRESH_TTL = timedelta(days=14)


class RegisterInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)


class LoginInput(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class RefreshInput(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=4096)


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr


class TokenPair(BaseModel):
    token_type: Literal["bearer"] = "bearer"
    access_token: str
    refresh_token: str
    expires_in: int = int(ACCESS_TTL.total_seconds())


def unauthorized(message="Invalid, expired or revoked token."):
    return APIError(401, "unauthorized", message, headers={"WWW-Authenticate": "Bearer"})


def make_tokens(session: AuthSession, secret: str):
    now = utcnow()
    common = {"sub": str(session.student_id), "sid": session.id, "iss": ISSUER, "iat": now}
    access = {**common, "type": "access", "jti": str(uuid4()), "exp": now + ACCESS_TTL}
    refresh = {**common, "type": "refresh", "jti": session.refresh_id, "exp": now + REFRESH_TTL}
    return TokenPair(
        access_token=jwt.encode(access, secret, algorithm="HS256"),
        refresh_token=jwt.encode(refresh, secret, algorithm="HS256"),
    )


def read_claims(token: str, token_type: str, secret: str):
    try:
        claims = jwt.decode(
            token, secret, algorithms=["HS256"], issuer=ISSUER,
            options={"require": ["sub", "sid", "iss", "iat", "exp", "jti", "type"]},
        )
        claims["student_id"] = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise unauthorized() from exc
    if claims["type"] != token_type:
        raise unauthorized()
    return claims


def access_session(
    request: Request,
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    if not credentials:
        raise unauthorized("Sign in and provide an access token.")
    claims = read_claims(credentials.credentials, "access", request.app.state.settings.jwt_secret)
    session = db.get(AuthSession, claims["sid"])
    if session is None or session.student_id != claims["student_id"]:
        raise unauthorized()
    return session


CurrentSession = Annotated[AuthSession, Depends(access_session)]


def current_student(db: DB, session: CurrentSession):
    student = db.get(Student, session.student_id)
    if student is None:
        raise unauthorized()
    return student


CurrentStudent = Annotated[Student, Depends(current_student)]


def lock_student(db: DB, student: Student):
    # Student-level lock serializes changes shared by onboarding, assessment and roadmap.
    db.execute(select(Student.id).where(Student.id == student.id).with_for_update()).scalar_one()


@router.post("/register", status_code=201, responses=errors(409))
def register(data: RegisterInput, db: DB) -> StudentOut:
    name = data.name.strip()
    if not name:
        raise APIError(422, "invalid_name", "Name cannot be blank.")
    student = Student(name=name, email=data.email.lower(), password_hash=passwords.hash(data.password))
    db.add(student)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if db.scalar(select(Student.id).where(Student.email == student.email)) is None:
            raise
        raise APIError(409, "email_taken", "An account already uses this email.") from exc
    return StudentOut.model_validate(student)


@router.post("/login", responses=errors(401))
def login(data: LoginInput, request: Request, db: DB) -> TokenPair:
    student = db.scalar(select(Student).where(Student.email == data.email.lower()))
    valid = passwords.verify(data.password, student.password_hash if student else dummy_password_hash)
    if not valid or student is None:
        raise unauthorized("Invalid email or password.")
    session = AuthSession(id=str(uuid4()), student_id=student.id, refresh_id=str(uuid4()))
    tokens = make_tokens(session, request.app.state.settings.jwt_secret)
    db.add(session)
    db.commit()
    return tokens


@router.post("/refresh", responses=errors(401))
def refresh(data: RefreshInput, request: Request, db: DB) -> TokenPair:
    secret = request.app.state.settings.jwt_secret
    claims = read_claims(data.refresh_token, "refresh", secret)
    session = db.scalar(select(AuthSession).where(AuthSession.id == claims["sid"]).with_for_update())
    if session is None or session.student_id != claims["student_id"] or session.refresh_id != claims["jti"]:
        raise unauthorized()
    session.refresh_id = str(uuid4())
    tokens = make_tokens(session, secret)
    db.commit()
    return tokens


@router.post("/logout", status_code=204, responses=errors(401))
def logout(db: DB, session: CurrentSession) -> Response:
    db.delete(session)
    db.commit()
    return Response(status_code=204)


@router.get("/me", responses=errors(401))
def me(student: CurrentStudent) -> StudentOut:
    return StudentOut.model_validate(student)
