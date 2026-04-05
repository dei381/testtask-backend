# Test Task Backend

Асинхронное REST API приложение на `aiohttp`, `SQLAlchemy`, `PostgreSQL`, `Alembic`, `Docker Compose`.

## Возможности

- авторизация пользователя и администратора по `email/password`
- просмотр текущего пользователя
- просмотр счетов и платежей пользователя
- CRUD пользователей для администратора
- webhook для пополнения баланса
- защита от повторного зачисления по одному `transaction_id`

## Данные по умолчанию

Пользователь:

- `email`: `user@example.com`
- `password`: `userpass123`

Администратор:

- `email`: `admin@example.com`
- `password`: `adminpass123`

Секрет webhook:

- `PAYMENT_SECRET=gfdmhghif38yrf9ew0jkf32`

## Запуск через Docker Compose

```bash
docker compose up --build
```

Приложение будет доступно на `http://localhost:8000`.

При старте контейнера автоматически выполняется:

- миграция базы `alembic upgrade head`
- запуск приложения

## Запуск без Docker Compose

1. Установить PostgreSQL и создать базу данных `testtask`.
2. Установить зависимости:

```bash
py -m pip install -r requirements.txt
```

3. Задать переменные окружения:

```bash
set DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/testtask
set JWT_SECRET=change-me-jwt-secret
set PAYMENT_SECRET=gfdmhghif38yrf9ew0jkf32
set APP_HOST=0.0.0.0
set APP_PORT=8000
```

4. Применить миграции:

```bash
alembic upgrade head
```

5. Запустить приложение:

```bash
py -m app.main
```

## Основные endpoint'ы

- `POST /api/v1/auth/login`
- `GET /api/v1/me`
- `GET /api/v1/me/accounts`
- `GET /api/v1/me/payments`
- `GET /api/v1/admin/me`
- `GET /api/v1/admin/users`
- `POST /api/v1/admin/users`
- `PATCH /api/v1/admin/users/{user_id}`
- `DELETE /api/v1/admin/users/{user_id}`
- `POST /api/v1/webhooks/payments`

## Пример логина

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"adminpass123"}'
```

## Пример webhook

Подпись считается как SHA256 от строки:

```text
{account_id}{amount}{transaction_id}{user_id}{secret_key}
```

Пример тела запроса:

```json
{
  "transaction_id": "5eae174f-7cd0-472c-bd36-35660f00132b",
  "user_id": 1,
  "account_id": 1,
  "amount": 100,
  "signature": "7b47e41efe564a062029da3367bde8844bea0fb049f894687cee5d57f2858bc8"
}
```

## Тесты

```bash
py -m pytest -q
```