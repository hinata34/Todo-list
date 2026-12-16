from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models import User
from app.schemas.user import UserCreate, UserUpdate


async def get_user_by_login(session: AsyncSession, login: str) -> User | None:
    """Пользователь по логину или None."""
    result = await session.execute(select(User).where(User.login == login))
    return result.scalar_one_or_none()


async def create_user(session: AsyncSession, data: UserCreate) -> User:
    """Создаёт пользователя, пароль сохраняется только в виде хеша."""
    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        login=data.login,
        password_hash=hash_password(data.password),
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        # логин уникальный, база не дала сохранить второй такой же
        await session.rollback()
        raise HTTPException(409, "Пользователь с таким логином уже существует")
    await session.refresh(user)
    return user


async def authenticate(
    session: AsyncSession, login: str, password: str
) -> User:
    """Проверка логина и пароля при входе."""
    user = await get_user_by_login(session, login)
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(401, "Неверный логин или пароль")
    return user


async def change_password(
    session: AsyncSession, user: User, old_password: str, new_password: str
) -> None:
    """Меняет пароль, если старый указан верно."""
    if not verify_password(old_password, user.password_hash):
        raise HTTPException(401, "Старый пароль указан неверно")
    user.password_hash = hash_password(new_password)
    await session.commit()


async def update_profile(
    session: AsyncSession, user: User, data: UserUpdate
) -> User:
    """Обновляет только переданные поля профиля."""
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    await session.commit()
    await session.refresh(user)
    return user
