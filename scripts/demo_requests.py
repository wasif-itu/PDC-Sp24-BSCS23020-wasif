import asyncio
import time

import httpx


BASE_URL = "http://127.0.0.1:8000"


async def post(client: httpx.AsyncClient, path: str, payload: dict) -> None:
    started = time.perf_counter()
    response = await client.post(f"{BASE_URL}{path}", json=payload)
    elapsed = time.perf_counter() - started
    print(f"{path} status={response.status_code} elapsed={elapsed:.2f}s")
    print(f"X-Student-ID={response.headers.get('X-Student-ID')}")
    print(response.json())
    print()


async def main() -> None:
    async with httpx.AsyncClient(timeout=10) as client:
        await post(
            client,
            "/llm/naive",
            {"prompt": "summarize chapter 4", "fail": True, "delay_seconds": 2},
        )

        await post(
            client,
            "/llm/resilient",
            {"prompt": "summarize chapter 4", "fail": True, "delay_seconds": 1},
        )
        await post(
            client,
            "/llm/resilient",
            {"prompt": "summarize chapter 4", "fail": True, "delay_seconds": 1},
        )
        await post(
            client,
            "/llm/resilient",
            {"prompt": "summarize chapter 4", "fail": True, "delay_seconds": 2},
        )


if __name__ == "__main__":
    asyncio.run(main())
