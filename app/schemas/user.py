from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic import field_validator, model_validator

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
Login = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=3,
        max_length=50,
        pattern=r"^[A-Za-z0-9_.-]+$",
    ),
]


def check_password(value: str) -> str:
    """Проверка пароля (bcrypt берёт только 72 байта)."""
    if len(value.encode()) > 72:
        raise ValueError("Пароль не должен быть длиннее 72 байт")
    if value.isdigit() or value.isalpha():
        raise ValueError("Пароль должен содержать и буквы, и цифры")
    return value


class UserCreate(BaseModel):
    """Данные для регистрации."""

    first_name: Name
    last_name: Name
    login: Login
    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        return check_password(value)


class UserUpdate(BaseModel):
    first_name: Name | None = None
    last_name: Name | None = None


class UserRead(BaseModel):
    """Пользователь в ответе API, без пароля."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    login: str
    created_at: datetime


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class PasswordChange(BaseModel):
    """Данные для смены пароля."""

    old_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value):
        return check_password(value)

    @model_validator(mode="after")
    def passwords_differ(self):
        if self.old_password == self.new_password:
            raise ValueError("Новый пароль должен отличаться от старого")
        return self
