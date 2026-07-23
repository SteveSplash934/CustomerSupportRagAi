import pytest
from httpx import ASGITransport, AsyncClient
from src.gateway.main import app


@pytest.mark.asyncio
async def test_health_check_endpoint():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        response = await ac.get("/api/v1/health")
    assert response.status_code in [200, 500]
    data = response.json()
    assert "success" in data
    assert "message" in data


@pytest.mark.asyncio
async def test_list_files_endpoint():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        response = await ac.get("/api/v1/files/list?limit=5&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "items" in data["data"]


@pytest.mark.asyncio
async def test_chat_history_non_existent_session():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        response = await ac.get(
            "/api/v1/chat/history?session_id=non_existent_session_id"
        )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["messages"] == []