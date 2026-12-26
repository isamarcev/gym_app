"""App on a real PostgreSQL; every test starts from an empty diary."""

import os
import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

ORIGIN = "https://gym.test"
TOKEN = "123456:TEST-TOKEN"
OWNER_ID = 900001


@pytest.fixture
async def app(monkeypatch):
    if not os.environ.get("POSTGRES_DB", "").endswith("_test"):
        pytest.skip("needs POSTGRES_* pointing at a database named *_test")
    for name, value in {
        "APP_ENV": "production",
        "APP_DEV_LOGIN": "false",
        "APP_DEBUG": "false",
        "APP_PUBLIC_ORIGIN": ORIGIN,
        "TELEGRAM_BOT_TOKEN": TOKEN,
        "TELEGRAM_ALLOWED_ID": str(OWNER_ID),
    }.items():
        monkeypatch.setenv(name, value)

    from gymlog.main.app import create_app

    application = create_app()
    engine = await application.state.dishka_container.get(AsyncEngine)
    async with engine.begin() as connection:
        await connection.execute(
            text("TRUNCATE owners, init_data_exchanges RESTART IDENTITY CASCADE")
        )
    yield application
    await application.state.dishka_container.close()
    await engine.dispose()


class Api:
    """HTTP client that behaves like the Mini App."""

    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http
        self.csrf = ""

    async def call(self, method: str, path: str, **kw) -> httpx.Response:
        headers = {
            "Origin": ORIGIN,
            "X-CSRF-Token": self.csrf,
            "Idempotency-Key": str(uuid.uuid4()),
            **kw.pop("headers", {}),
        }
        return await self.http.request(method, f"/v1{path}", headers=headers, **kw)

    async def ok(self, method: str, path: str, **kw):
        response = await self.call(method, path, **kw)
        assert response.status_code < 300, response.text
        return response.json()["data"]

    async def event(self, session: dict, body: dict, **headers: str) -> dict:
        return await self.ok(
            "POST",
            f"/sessions/{session['id']}/events",
            json=body,
            headers={"If-Match": f'"{session["version"]}"', **headers},
        )

    async def confirm(self, session: dict, row: dict, kg: str | None, reps: int, **kw):
        return await self.event(
            session,
            {
                "type": "confirm_set",
                "set_id": row["id"],
                "actual": {"load_kg": kg, "reps": reps, **kw},
            },
        )


@pytest.fixture
async def http(app) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=ORIGIN) as client:
        yield client


@pytest.fixture
async def api(http) -> Api:
    from tests.integrational.test_auth import init_data

    client = Api(http)
    await client.ok("POST", "/auth/telegram", json={"initData": init_data()})
    client.csrf = (await client.ok("GET", "/me"))["csrfToken"]
    return client
