from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import (
    as_utc,
    generate_session_token,
    hash_password,
    hash_token,
    utcnow,
    verify_password,
)
from app.models import AuthSession, User


class UsernameTakenError(Exception):
    pass


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def ensure_single_user(db: Session, username: str) -> User:
    user = get_user_by_username(db, username)
    if user is None:
        user = User(username=username, password_hash=None)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def register_user(db: Session, username: str, password: str) -> User:
    if get_user_by_username(db, username) is not None:
        raise UsernameTakenError(username)
    user = User(username=username, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = get_user_by_username(db, username)
    if user is None or user.password_hash is None:
        # Perform a dummy verification to keep timing uniform for unknown users.
        hash_password("dummy-password")
        return None
    if not verify_password(user.password_hash, password):
        return None
    return user


def create_session(db: Session, user: User, ttl_hours: int) -> str:
    raw_token = generate_session_token()
    expires_at = utcnow() + timedelta(hours=ttl_hours)
    db.add(AuthSession(user_id=user.id, token_hash=hash_token(raw_token), expires_at=expires_at))
    db.commit()
    return raw_token


def get_user_by_session_token(db: Session, raw_token: str) -> User | None:
    token_hash = hash_token(raw_token)
    auth_session = db.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash))
    if auth_session is None:
        return None
    if as_utc(auth_session.expires_at) <= utcnow():
        db.delete(auth_session)
        db.commit()
        return None
    return db.get(User, auth_session.user_id)


def revoke_session(db: Session, raw_token: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == hash_token(raw_token)))
    db.commit()
