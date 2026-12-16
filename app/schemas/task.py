from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.task import TaskStatus

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Description = Annotated[str, StringConstraints(max_length=2000)]
Priority = Annotated[int, Field(ge=1, le=3)]


class TaskCreate(BaseModel):
    """Данные для создания задачи."""

    title: Title
    description: Description | None = None
    priority: Priority = 2
    due_date: datetime | None = None
    category_id: int | None = Field(default=None, ge=1)


class TaskUpdate(BaseModel):
    """Меняются только переданные поля."""

    title: Title | None = None
    description: Description | None = None
    priority: Priority | None = None
    status: TaskStatus | None = None
    due_date: datetime | None = None
    category_id: int | None = Field(default=None, ge=1)

    @field_validator("title", "priority", "status")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("Поле не может быть null")
        return value


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: int
    due_date: datetime | None
    category_id: int | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class TaskFilters(BaseModel):
    """Фильтры, сортировка и страницы."""

    status: TaskStatus | None = None
    category_id: int | None = Field(default=None, ge=1)
    priority: Priority | None = None
    search: str | None = Field(default=None, min_length=1, max_length=100)
    due_from: date | None = None
    due_to: date | None = None
    sort_by: Literal["created_at", "due_date", "priority", "title"] = (
        "created_at"
    )
    order: Literal["asc", "desc"] = "desc"
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)

    @model_validator(mode="after")
    def check_period(self):
        if self.due_from and self.due_to and self.due_from > self.due_to:
            raise ValueError("due_from не может быть больше due_to")
        return self


class TaskPage(BaseModel):
    """Страница списка задач."""

    items: list[TaskRead]
    total: int
    page: int
    size: int
    pages: int
