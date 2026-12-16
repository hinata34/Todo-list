from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.task import (
    TaskCreate,
    TaskFilters,
    TaskPage,
    TaskRead,
    TaskStatusUpdate,
    TaskUpdate,
)
from app.services import task as task_service

router = APIRouter(prefix="/tasks", tags=["tasks"])

TaskId = Annotated[int, Path(ge=1)]


@router.get("", response_model=TaskPage)
async def list_tasks(
    filters: Annotated[TaskFilters, Query()],
    user: CurrentUser,
    session: SessionDep,
):
    """Список задач с фильтрами и страницами."""
    return await task_service.list_tasks(session, user, filters)


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    data: TaskCreate, user: CurrentUser, session: SessionDep
):
    """Создание задачи."""
    return await task_service.create_task(session, user, data)


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    user: CurrentUser, session: SessionDep, task_id: TaskId
):
    """Одна задача по id."""
    return await task_service.get_task(session, user, task_id)


@router.patch("/{task_id}", response_model=TaskRead)
async def update_task(
    data: TaskUpdate,
    user: CurrentUser,
    session: SessionDep,
    task_id: TaskId,
):
    """Изменение задачи, меняются только переданные поля."""
    return await task_service.update_task(session, user, task_id, data)


@router.patch("/{task_id}/status", response_model=TaskRead)
async def change_status(
    data: TaskStatusUpdate,
    user: CurrentUser,
    session: SessionDep,
    task_id: TaskId,
):
    """Смена статуса задачи."""
    return await task_service.change_status(
        session, user, task_id, data.status
    )


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    user: CurrentUser, session: SessionDep, task_id: TaskId
):
    """Удаление задачи."""
    await task_service.delete_task(session, user, task_id)
