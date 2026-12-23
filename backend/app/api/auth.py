from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.csrf import clear_csrf_cookie, generate_csrf_token, require_origin_only, set_csrf_cookie
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.rate_limit import client_ip, rate_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models.entities import UserSetting
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserOut

router = APIRouter()


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


def _clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.auth_cookie_name,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


def _set_session_cookies(response: Response, token: str) -> None:
    _set_auth_cookie(response, token)
    set_csrf_cookie(response, generate_csrf_token())


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    require_origin_only(request)
    ip = client_ip(request)
    rate_limiter.hit(f"register:{ip}", settings.rate_limit_register_per_minute, 60)

    email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip() or "Admin",
        is_active=True,
    )
    db.add(user)
    db.flush()  # get user.id
    db.add(UserSetting(user_id=user.id))
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id))
    _set_session_cookies(response, token)
    return AuthResponse(user=UserOut.model_validate(user), message="Account created")


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    require_origin_only(request)
    ip = client_ip(request)
    email = payload.email.lower().strip()
    rate_limiter.hit(f"login:{ip}", settings.rate_limit_login_per_minute, 60)
    rate_limiter.hit(f"login-email:{email}", settings.rate_limit_login_per_minute, 60)

    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token(str(user.id))
    _set_session_cookies(response, token)
    return AuthResponse(user=UserOut.model_validate(user), message="Logged in")


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    _user: User = Depends(get_current_user),
) -> dict[str, str]:
    # Authenticated state-changing action: require CSRF token.
    from app.core.csrf import enforce_csrf

    enforce_csrf(request, require_token=True)
    _clear_auth_cookie(response)
    clear_csrf_cookie(response)
    return {"message": "Logged out"}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)
