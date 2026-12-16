import math
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Task, TaskStatus, User
from app.schemas.task import TaskCreate, TaskFilters, TaskPage, TaskUpdate
from app.services.category import get_category

# по каким полям можно сортировать список задач
SORT_COLUMNS = {
    "created_at": Task.created_at,
    "due_date": Task.due_date,
    "priority": Task.priority,
    "title": Task.title,
}


def apply_status(task: Task, status: TaskStatus) -> None:
    """Меняет статус и дату выполнения."""
    if status == TaskStatus.DONE and task.status != TaskStatus.DONE:
        task.completed_at = datetime.now(timezone.utc)
    elif status != TaskStatus.DONE:
        task.completed_at = None
    task.status = status


def build_conditions(user: User, filters: TaskFilters) -> list:
    """Условия WHERE по переданным фильтрам."""
    conditions = [Task.user_id == user.id]
    if filters.status is not None:
        conditions.append(Task.status == filters.status)
    if filters.category_id is not None:
        conditions.append(Task.category_id == filters.category_id)
    if filters.priority is not None:
        conditions.append(Task.priority == filters.priority)
    if filters.search:
        # autoescape, чтобы % и _ искались как обычные символы
        conditions.append(
            Task.title.icontains(filters.search, autoescape=True)
        )
    if filters.due_from is not None:
        conditions.append(cast(Task.due_date, Date) >= filters.due_from)
    if filters.due_to is not None:
        conditions.append(cast(Task.due_date, Date) <= filters.due_to)
    return conditions


async def list_tasks(
    session: AsyncSession, user: User, filters: TaskFilters
) -> TaskPage:
    """Одна страница задач и общее количество для пагинации."""
    conditions = build_conditions(user, filters)

    # сначала считаем все подходящие задачи, потом берём нужную страницу
    total = await session.scalar(
        select(func.count(Task.id)).where(*conditions)
    )

    # задачи без срока идут в конце, при равных значениях порядок по id
    column = SORT_COLUMNS[filters.sort_by]
    if filters.order == "asc":
        order_by = [column.asc().nulls_last(), Task.id.asc()]
    else:
        order_by = [column.desc().nulls_last(), Task.id.desc()]
    query = (
        select(Task)
        .where(*conditions)
        .order_by(*order_by)
        .offset((filters.page - 1) * filters.size)
        .limit(filters.size)
    )
    result = await session.execute(query)

    return TaskPage(
        items=list(result.scalars().all()),
        total=total,
        page=filters.page,
        size=filters.size,
        pages=math.ceil(total / filters.size),
    )


async def get_task(session: AsyncSession, user: User, task_id: int) -> Task:
    """Задача пользователя, чужие не найдутся."""
    result = await session.execute(
        select(Task).where(Task.id == task_id, Task.user_id == user.id)
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(404, "Задача не найдена")
    return task


async def save_task(session: AsyncSession, task: Task) -> Task:
    """Сохраняет задачу и подтягивает даты, которые проставила база."""
    await session.commit()
    await session.refresh(task)
    return task


async def create_task(
    session: AsyncSession, user: User, data: TaskCreate
) -> Task:
    """Создаёт задачу, категория должна принадлежать пользователю."""
    if data.category_id is not None:
        await get_category(session, user, data.category_id)

    task = Task(**data.model_dump(), user_id=user.id)
    session.add(task)
    return await save_task(session, task)


async def update_task(
    session: AsyncSession, user: User, task_id: int, data: TaskUpdate
) -> Task:
    task = await get_task(session, user, task_id)
    # exclude_unset: берём только поля, которые реально прислали
    changes = data.model_dump(exclude_unset=True)

    if changes.get("category_id") is not None:
        await get_category(session, user, changes["category_id"])

    # статус меняем отдельно, чтобы обновилась дата выполнения
    status = changes.pop("status", None)
    if status is not None:
        apply_status(task, status)

    for field, value in changes.items():
        setattr(task, field, value)
    return await save_task(session, task)


async def change_status(
    session: AsyncSession, user: User, task_id: int, status: TaskStatus
) -> Task:
    task = await get_task(session, user, task_id)
    apply_status(task, status)
    return await save_task(session, task)


async def delete_task(session: AsyncSession, user: User, task_id: int) -> None:
    task = await get_task(session, user, task_id)
    await session.delete(task)
    await session.commit()
