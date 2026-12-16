# To-Do App

Бэкенд приложения для управления задачами. Итоговый проект по курсу
«Язык Python для разработчиков».

Пользователь регистрируется, создаёт категории и задачи, меняет их статус,
фильтрует и сортирует список. Каждый видит только свои данные.

**Стек:** Python 3.12, FastAPI, Pydantic, SQLAlchemy (async), PostgreSQL,
Alembic, JWT, Pytest, Docker Compose.

## Запуск

```bash
docker compose up -d --build
```

База и таблицы создаются автоматически при первом запуске.

- API: http://localhost:8000/api/v1
- Swagger: http://localhost:8000/docs

Остановить: `docker compose down` (с удалением данных: `docker compose down -v`).

## Тесты

```bash
docker compose --profile test run --rm --build tests
```

Запускаются все тесты, включая E2E (`examples/test_e2e.py`), который ходит
в запущенный сервис по HTTP. Тесты используют отдельную базу `todo_test`.

Локально:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d
pytest --cov=app      # обычные тесты
pytest examples       # E2E
flake8                # PEP8
```

## Структура

```
app/
  api/        эндпоинты и зависимости (текущий пользователь, сессия БД)
  core/       настройки, пароли и токены
  db/         подключение к базе
  models/     таблицы SQLAlchemy
  schemas/    схемы Pydantic
  services/   логика работы с данными
  main.py     создание приложения
alembic/      миграции
tests/        тесты
examples/     E2E-тест
```

## Модель данных

- **users** — id, имя, фамилия, логин (уникальный), хеш пароля, дата создания.
- **categories** — id, название, user_id. Название уникально в пределах пользователя.
- **tasks** — id, название, описание, статус (`new`, `in_progress`, `done`),
  приоритет (1–3), срок, даты создания, изменения и выполнения, user_id, category_id.

Таблицы в 3НФ: данные не дублируются, задача ссылается на категорию по id.
При удалении категории задачи остаются без категории.

## API

Все запросы, кроме регистрации, входа и обновления токена, требуют
заголовок `Authorization: Bearer <access_token>`.

| Метод  | Путь                    | Что делает                           |
|--------|-------------------------|--------------------------------------|
| POST   | /auth/register          | регистрация                          |
| POST   | /auth/login             | вход (форма: `username`, `password`) |
| POST   | /auth/refresh           | новые токены по refresh-токену       |
| POST   | /auth/change-password   | смена пароля                         |
| GET    | /users/me               | профиль                              |
| PATCH  | /users/me               | изменить имя и фамилию               |
| GET    | /categories             | список категорий                     |
| POST   | /categories             | создать категорию                    |
| GET    | /categories/{id}        | получить категорию                   |
| PUT    | /categories/{id}        | переименовать                        |
| DELETE | /categories/{id}        | удалить                              |
| GET    | /tasks                  | список задач                         |
| POST   | /tasks                  | создать задачу                       |
| GET    | /tasks/{id}             | получить задачу                      |
| PATCH  | /tasks/{id}             | изменить задачу                      |
| PATCH  | /tasks/{id}/status      | сменить статус                       |
| DELETE | /tasks/{id}             | удалить задачу                       |

Параметры `GET /tasks`:

- фильтры: `status`, `category_id`, `priority`, `search` (поиск по названию),
  `due_from` и `due_to` (даты в формате `2030-01-31`);
- сортировка: `sort_by` = `created_at` | `due_date` | `priority` | `title`,
  `order` = `asc` | `desc`;
- страницы: `page` (с 1), `size` (до 100).

## Пример

```bash
API=http://localhost:8000/api/v1

curl -X POST $API/auth/register -H "Content-Type: application/json" \
  -d '{"first_name":"Иван","last_name":"Иванов","login":"ivan","password":"secret123"}'

TOKEN=$(curl -s -X POST $API/auth/login -d "username=ivan&password=secret123" | jq -r .access_token)

curl -X POST $API/tasks -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"title":"Сдать отчёт","priority":3}'

curl "$API/tasks?status=new&sort_by=priority" -H "Authorization: Bearer $TOKEN"
```
