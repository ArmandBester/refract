from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.deps import CurrentUser, DbDep, SettingsDep
from app.api.schemas import AuthMeResponse, LoginRequest, RegisterRequest, UserOut
from app.services.auth import (
    UsernameTakenError,
    authenticate,
    create_session,
    register_user,
    revoke_session,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbDep, settings: SettingsDep) -> UserOut:
    if settings.auth_mode != "multi_user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is disabled in single_user mode",
        )
    try:
        user = register_user(db, payload.username, payload.password)
    except UsernameTakenError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Username is already taken"
        ) from exc
    return UserOut.model_validate(user)


@router.post("/login", response_model=UserOut)
def login(
    payload: LoginRequest,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
) -> UserOut:
    if settings.auth_mode != "multi_user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Login is disabled in single_user mode",
        )
    user = authenticate(db, payload.username, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password"
        )
    raw_token = create_session(db, user, settings.session_ttl_hours)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return UserOut.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
) -> None:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if settings.auth_mode == "multi_user" and raw_token:
        revoke_session(db, raw_token)
    response.delete_cookie(key=settings.session_cookie_name, path="/")


@router.get("/me", response_model=AuthMeResponse)
def me(current_user: CurrentUser, settings: SettingsDep) -> AuthMeResponse:
    return AuthMeResponse(mode=settings.auth_mode, user=UserOut.model_validate(current_user))
