from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings

# тип токена пишем внутрь, чтобы refresh нельзя было использовать как access
ACCESS_TOKEN = "access"
REFRESH_TOKEN = "refresh"


def hash_password(password: str) -> str:
    """Хеш пароля."""
    salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds)
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(password: str, password_hash: str) -> bool:
    """Проверка пароля."""
    # bcrypt не принимает пароли длиннее 72 байт, такие не могли сохраниться
    if len(password.encode()) > 72:
        return False
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def _create_token(user_id: int, token_type: str, lifetime: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(payload, settings.secret_key, settings.algorithm)


def create_access_token(user_id: int) -> str:
    lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    return _create_token(user_id, ACCESS_TOKEN, lifetime)


def create_refresh_token(user_id: int) -> str:
    lifetime = timedelta(days=settings.refresh_token_expire_days)
    return _create_token(user_id, REFRESH_TOKEN, lifetime)


def decode_token(token: str, expected_type: str) -> int | None:
    """Возвращает id пользователя из токена или None."""
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != expected_type:
        return None
    return int(payload["sub"])
