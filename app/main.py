from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app.api.routes import auth, categories, tasks, users
from app.core.config import settings

app = FastAPI(title=settings.app_name, version="1.0.0")


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request, exc: RequestValidationError
):
    """Короткий ответ 422: только поле и текст ошибки."""
    errors = []
    for error in exc.errors():
        # loc выглядит как ("body", "password") или ("query", "page")
        field = ".".join(str(part) for part in error["loc"][1:])
        if error["type"] == "json_invalid":
            field = "body"
        message = error["msg"].removeprefix("Value error, ")
        errors.append({"field": field or "body", "message": message})
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(DataError)
async def data_error_handler(request: Request, exc: DataError):
    """База не приняла значение, например слишком большое число."""
    return JSONResponse(
        status_code=422,
        content={
            "detail": [{"field": "body", "message": "Некорректные данные"}]
        },
    )


@app.get("/health", tags=["health"])
async def health():
    """Проверка, что сервис запущен."""
    return {"status": "ok"}


for router in (auth.router, users.router, categories.router, tasks.router):
    app.include_router(router, prefix=settings.api_prefix)
