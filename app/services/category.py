from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, User


async def list_categories(
    session: AsyncSession, user: User
) -> list[Category]:
    """Категории пользователя по алфавиту."""
    result = await session.execute(
        select(Category)
        .where(Category.user_id == user.id)
        .order_by(Category.name)
    )
    return list(result.scalars().all())


async def get_category(
    session: AsyncSession, user: User, category_id: int
) -> Category:
    """Категория пользователя, чужие не найдутся."""
    result = await session.execute(
        select(Category).where(
            Category.id == category_id, Category.user_id == user.id
        )
    )
    category = result.scalar_one_or_none()
    if category is None:
        raise HTTPException(404, "Категория не найдена")
    return category


async def save_category(session: AsyncSession, category: Category) -> Category:
    """Сохраняет категорию, названия у пользователя не повторяются."""
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Категория с таким названием уже есть")
    await session.refresh(category)
    return category


async def create_category(
    session: AsyncSession, user: User, name: str
) -> Category:
    category = Category(name=name, user_id=user.id)
    session.add(category)
    return await save_category(session, category)


async def update_category(
    session: AsyncSession, user: User, category_id: int, name: str
) -> Category:
    category = await get_category(session, user, category_id)
    category.name = name
    return await save_category(session, category)


async def delete_category(
    session: AsyncSession, user: User, category_id: int
) -> None:
    """Задачи из категории останутся без категории."""
    category = await get_category(session, user, category_id)
    await session.delete(category)
    await session.commit()
