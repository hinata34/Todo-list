from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, SessionDep
from app.core.security import (
    REFRESH_TOKEN,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.models import User
from app.schemas.user import (
    PasswordChange,
    RefreshRequest,
    TokenPair,
    UserCreate,
    UserRead,
)
from app.services import user as user_service

router = APIRouter(prefix="/auth", tags=["auth"])


def make_tokens(user_id: int) -> TokenPair:
    """Пара токенов: access на 30 минут, refresh на 7 дней."""
    return TokenPair(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
    )


@router.post(
    "/register", response_model=UserRead, status_code=status.HTTP_201_CREATED
)
async def register(data: UserCreate, session: SessionDep):
    """Регистрация нового пользователя."""
    return await user_service.create_user(session, data)


@router.post("/login", response_model=TokenPair)
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
):
    """Вход, данные передаются формой."""
    user = await user_service.authenticate(
        session, form.username, form.password
    )
    return make_tokens(user.id)


@router.post("/refresh", response_model=TokenPair)
async def refresh(data: RefreshRequest, session: SessionDep):
    """Новые токены по refresh-токену."""
    user_id = decode_token(data.refresh_token, REFRESH_TOKEN)
    user = await session.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(401, "Недействительный refresh-токен")
    return make_tokens(user.id)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    data: PasswordChange, user: CurrentUser, session: SessionDep
):
    """Смена пароля, нужен старый пароль."""
    await user_service.change_password(
        session, user, data.old_password, data.new_password
    )
