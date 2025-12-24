"""Ограничение запросов к эндпоинтам с помощью Redis, FastApi"""

# Импорт uvicorn — ASGI-сервер для запуска FastAPI-приложения
import uvicorn

# random нужен для генерации уникального member в Redis ZSET
import random

# time — для получения текущего времени (timestamp)
from time import time

# lru_cache — чтобы создавать Redis и RateLimiter один раз (singleton)
from functools import lru_cache

# Типы FastAPI
from fastapi import FastAPI, HTTPException, status, Request, Body, Depends

# Асинхронный Redis-клиент
from redis.asyncio import Redis

from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter

# Кэшируем подключение к Redis (один клиент на всё приложение)
@lru_cache
def get_redis() -> Redis:
    # Создаём асинхронное подключение к Redis
    # decode_responses=True — чтобы Redis возвращал строки, а не bytes
    return Redis(host="localhost", port=6379, decode_responses=True)

# Счётчик заблокированных запросов по endpoint
rate_limited_counter = Counter(
    "rate_limited_requests_total",
    "Total number of requests blocked by rate limiter",
    ["endpoint"]
)
# Класс, инкапсулирующий логику rate limiting
class RateLimiter:
    def __init__(self, redis: Redis):
        # Сохраняем Redis-клиент
        self.redis = redis

    # Метод проверяет, разрешён ли запрос
    async def is_allowed(
        self,
        ip_address: str,        # IP клиента
        endpoint: str,          # имя endpoint (для разделения лимитов)
        max_requests: int,      # максимум запросов
        window_seconds: int,    # окно времени в секундах
    ) -> bool:

        # Формируем ключ Redis
        # Пример: rate_limiter:sql_code:127.0.0.1
        key = f"rate_limiter:{endpoint}:{ip_address}"

        # Текущее время в миллисекундах
        now_ms = int(time() * 1000)

        # Начало окна (sliding window)
        window_start = now_ms - window_seconds * 1000

        # Уникальный member для ZSET
        # score = время, value = уникальная строка
        member = f"{now_ms}-{random.randint(0, 100_000)}"

        # Pipeline — чтобы выполнить несколько команд за один round-trip
        async with self.redis.pipeline() as pipe:
            # Удаляем старые запросы, вышедшие за окно
            pipe.zremrangebyscore(key, 0, window_start)

            # Считаем количество запросов в окне
            pipe.zcard(key)

            # Добавляем текущий запрос
            pipe.zadd(key, {member: now_ms})

            # Устанавливаем TTL ключа (чтобы Redis чистился сам)
            pipe.expire(key, window_seconds)

            # Выполняем все команды
            _, current_count, _, _ = await pipe.execute()

        # Если запросов меньше лимита — разрешаем
        return current_count < max_requests


# Кэшируем RateLimiter (один экземпляр на приложение)
@lru_cache
def get_rate_limiter() -> RateLimiter:
    # Передаём Redis-клиент в RateLimiter
    return RateLimiter(get_redis())


# Фабрика зависимостей для разных endpoint'ов
def rate_limiter_factory(
    endpoint: str,         # имя endpoint
    max_requests: int,     # лимит запросов
    window_seconds: int,   # окно времени
):
    # Dependency-функция FastAPI
    async def dependency(
        request: Request,                              # HTTP-запрос
        rate_limiter: RateLimiter = Depends(get_rate_limiter),  # внедрение RateLimiter
    ):
        # Получаем IP клиента
        ip_address = request.client.host

        # Проверяем, разрешён ли запрос
        allowed = await rate_limiter.is_allowed(
            ip_address=ip_address,
            endpoint=endpoint,
            max_requests=max_requests,
            window_seconds=window_seconds,
        )

        # Если лимит превышен — кидаем 429
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests",
            )


    return dependency





app = FastAPI()

rate_limiter_sql = rate_limiter_factory("sql_code", max_requests=5, window_seconds=5)
rate_limiter_python = rate_limiter_factory("python_code", max_requests=5, window_seconds=5)


# Endpoint для SQL-кода
@app.post("/sql_code", dependencies=[Depends(rate_limiter_sql)])
async def send_sql_code(
    # Тело запроса: {"code": "..."}
    code: str = Body(embed=True)
):
    # Если дошли сюда — лимит не превышен
    return {"ok": True}


# Endpoint для Python-кода
@app.post("/python_code", dependencies=[Depends(rate_limiter_python)])
async def send_python_code(
    code: str = Body(embed=True)
):
    return {"ok": True}

instrumentator = Instrumentator(
    should_group_status_codes=False,  # показываем отдельные коды
    should_ignore_untemplated=True    # игнорируем endpoint без шаблона
)
instrumentator.instrument(app).expose(app)  # добавляет /metrics автоматически



if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

