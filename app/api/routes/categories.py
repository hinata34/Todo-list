from typing import Annotated

from fastapi import APIRouter, Path, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.services import category as category_service

router = APIRouter(prefix="/categories", tags=["categories"])

CategoryId = Annotated[int, Path(ge=1)]


@router.get("", response_model=list[CategoryRead])
async def list_categories(user: CurrentUser, session: SessionDep):
    """Все категории пользователя."""
    return await category_service.list_categories(session, user)


@router.post(
    "", response_model=CategoryRead, status_code=status.HTTP_201_CREATED
)
async def create_category(
    data: CategoryCreate, user: CurrentUser, session: SessionDep
):
    """Создание категории."""
    return await category_service.create_category(session, user, data.name)


@router.get("/{category_id}", response_model=CategoryRead)
async def get_category(
    user: CurrentUser, session: SessionDep, category_id: CategoryId
):
    """Одна категория по id."""
    return await category_service.get_category(session, user, category_id)


@router.put("/{category_id}", response_model=CategoryRead)
async def update_category(
    data: CategoryUpdate,
    user: CurrentUser,
    session: SessionDep,
    category_id: CategoryId,
):
    """Переименование категории."""
    return await category_service.update_category(
        session, user, category_id, data.name
    )


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    user: CurrentUser, session: SessionDep, category_id: CategoryId
):
    """Удаление категории, задачи из неё остаются."""
    await category_service.delete_category(session, user, category_id)
