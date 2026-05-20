import time

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import STUDENT_ID, app, circuit_breaker


@pytest.fixture(autouse=True)
def reset_circuit():
    circuit_breaker.reset()


@pytest.mark.asyncio
async def test_every_response_has_student_id_header():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.headers["X-Student-ID"] == STUDENT_ID


@pytest.mark.asyncio
async def test_naive_endpoint_waits_for_failing_llm_before_erroring():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        started = time.perf_counter()
        response = await client.post(
            "/llm/naive",
            json={"prompt": "chapter 4", "fail": True, "delay_seconds": 0.25},
        )
        elapsed = time.perf_counter() - started

    assert response.status_code == 504
    assert elapsed >= 0.25
    assert response.headers["X-Student-ID"] == STUDENT_ID


@pytest.mark.asyncio
async def test_resilient_endpoint_opens_circuit_and_fails_fast_with_fallback():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for _ in range(2):
            response = await client.post(
                "/llm/resilient",
                json={"prompt": "chapter 4", "fail": True, "delay_seconds": 0.1},
            )
            assert response.status_code == 200
            assert response.json()["source"] == "fallback"

        started = time.perf_counter()
        blocked = await client.post(
            "/llm/resilient",
            json={"prompt": "chapter 4", "fail": True, "delay_seconds": 0.5},
        )
        elapsed = time.perf_counter() - started

    assert elapsed < 0.1
    assert blocked.json()["source"] == "fallback"
    assert blocked.json()["circuit_state"] == "open"
    assert blocked.headers["X-Student-ID"] == STUDENT_ID
