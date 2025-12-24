import pytest
from httpx import AsyncClient
from fastapi import status

from main import app, get_redis


@pytest.fixture(autouse=True)
async def clear_redis():
    """
    Очищаем Redis перед каждым тестом,
    чтобы тесты были изолированы.
    """
    redis = get_redis()
    await redis.flushdb()
    yield
    await redis.flushdb()


@pytest.mark.asyncio
async def test_sql_code_allowed_within_limit():
    """
    Проверяем:
    запросы проходят, если не превышен лимит
    """
    async with AsyncClient(app=app, base_url="http://test") as client:
        for _ in range(5):
            response = await client.post(
                "/sql_code",
                json={"code": "SELECT 1"}
            )
            assert response.status_code == status.HTTP_200_OK


@pytest.mark.asyncio
async def test_sql_code_blocked_after_limit():
    """
    Проверяем:
    6-й запрос блокируется (429)
    """
    async with AsyncClient(app=app, base_url="http://test") as client:
        for _ in range(5):
            await client.post(
                "/sql_code",
                json={"code": "SELECT 1"}
            )

        response = await client.post(
            "/sql_code",
            json={"code": "SELECT 1"}
        )

        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert response.json()["detail"] == "Too many requests"


@pytest.mark.asyncio
async def test_python_code_has_separate_limit():
    """
    Проверяем:
    лимиты для разных endpoint независимы
    """
    async with AsyncClient(app=app, base_url="http://test") as client:
        # Забиваем лимит sql_code
        for _ in range(5):
            await client.post("/sql_code", json={"code": "SELECT 1"})

        # python_code всё ещё доступен
        response = await client.post(
            "/python_code",
            json={"code": "print(1)"}
        )

        assert response.status_code == status.HTTP_200_OK


@pytest.mark.asyncio
async def test_rate_limit_resets_after_window():
    """
    Проверяем:
    после окончания окна лимит сбрасывается
    """
    async with AsyncClient(app=app, base_url="http://test") as client:
        for _ in range(5):
            await client.post("/sql_code", json={"code": "SELECT 1"})

        # Лимит превышен
        response = await client.post("/sql_code", json={"code": "SELECT 1"})
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS

        # Ждём больше window_seconds (5 сек)
        await asyncio.sleep(5)

        # Снова разрешено
        response = await client.post("/sql_code", json={"code": "SELECT 1"})
        assert response.status_code == status.HTTP_200_OK
