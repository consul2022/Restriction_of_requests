# FastAPI Redis Rate Limiter

Асинхронный **Rate Limiter** для FastAPI на основе **Redis**.  
Реализован алгоритм **Sliding Window** с использованием `ZSET`.

Проект демонстрирует практический, production‑style подход к:
- ограничению количества запросов
- работе с Redis в асинхронном режиме
- использованию dependency injection в FastAPI
- проектированию backend‑сервисов

---

## 🚀 Возможности

- Ограничение запросов **по IP**
- Отдельные лимиты **для каждого endpoint**
- Sliding Window (не Fixed Window)
- Асинхронный Redis (`redis.asyncio`)
- Dependency‑based rate limiting
- Чистая архитектура и читаемый код

---

## 🧠 Как работает Rate Limiting

Используется алгоритм **Sliding Window**:

1. Для каждого запроса формируется ключ Redis:
   ```
   rate_limiter:{endpoint}:{ip}
   ```
2. Запросы сохраняются в `ZSET`:
   - `score` — timestamp запроса
   - `value` — уникальный идентификатор
3. При каждом новом запросе:
   - удаляются устаревшие записи
   - считается количество запросов в окне
   - при превышении лимита возвращается `HTTP 429`

---

## 🛠️ Стек технологий

- Python 3.10+
- FastAPI
- Redis
- redis‑py (`redis.asyncio`)
- Uvicorn

---

## 📦 Установка

### 1. Клонировать проект
```bash
git clone https://github.com/your-username/fastapi-redis-rate-limiter.git
cd fastapi-redis-rate-limiter
```

### 2. Создать виртуальное окружение
```bash
python -m venv venv
source venv/bin/activate  # Linux / macOS
venv\Scripts\activate     # Windows
```

### 3. Установить зависимости
```bash
pip install fastapi uvicorn redis
```

---

## 🧱 Запуск Redis

### Через Docker (рекомендуется)
```bash
docker run -d -p 6379:6379 redis
```

### Или локально
Redis должен быть доступен по адресу:
```
localhost:6379
```

---

## ▶️ Запуск приложения

```bash
python main.py
```

Приложение будет доступно по адресу:
```
http://localhost:8000
```

Swagger UI:
```
http://localhost:8000/docs
```

---

## 📌 Endpoints

### POST `/sql_code`
- Лимит: **5 запросов за 5 секунд**

Пример запроса:
```json
{
  "code": "SELECT * FROM users"
}
```

---

### POST `/python_code`
- Лимит: **5 запросов за 5 секунд**

Пример запроса:
```json
{
  "code": "print('Hello, world!')"
}
```

---

## ❌ Превышение лимита

HTTP статус:
```
429 Too Many Requests
```

Ответ:
```json
{
  "detail": "Too many requests"
}
```

---

## 🧩 Структура проекта

```text
.
├── main.py
├── README.md
└── requirements.txt  (опционально)
```

---

## 🧪 Идеи для улучшения

- Atomic Lua‑script для Redis
- Middleware‑based rate limiting
- Unit‑тесты (pytest + httpx)
- Prometheus метрики
- Rate limit по user_id / token
- Версия для System Design интервью

---

## 📄 Лицензия

MIT License
