"""Login, replay, CSRF and ownership (acceptance 8)."""

import hashlib
import hmac
import json
import time
import uuid
from urllib.parse import urlencode

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tests.integrational.conftest import ORIGIN
from tests.integrational.conftest import OWNER_ID
from tests.integrational.conftest import TOKEN
from tests.integrational.conftest import Api


def init_data(user_id: int = OWNER_ID, age: int = 0, token: str = TOKEN) -> str:
    fields = {
        "auth_date": str(int(time.time()) - age),
        "query_id": uuid.uuid4().hex,
        "user": json.dumps({"id": user_id, "first_name": "Ігор"}),
    }
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


async def login(http, data: str):
    return await http.post(
        "/v1/auth/telegram", json={"initData": data}, headers={"Origin": ORIGIN}
    )


async def test_login_sets_a_locked_down_cookie(http):
    response = await login(http, init_data())
    cookie = response.headers["set-cookie"].lower()
    assert response.status_code == 200
    for flag in ("httponly", "secure", "samesite=lax", "max-age=43200"):
        assert flag in cookie


async def test_bad_logins_are_refused(http):
    assert (await login(http, init_data(token="1:FAKE"))).status_code == 401
    assert (await login(http, init_data(age=301))).status_code == 401
    assert (await login(http, init_data(user_id=1))).status_code == 403
    once = init_data()
    assert (await login(http, once)).status_code == 200
    replay = await login(http, once)
    assert (replay.status_code, replay.json()["error"]["code"]) == (401, "auth.replayed")
    foreign = await http.post(
        "/v1/auth/telegram",
        json={"initData": init_data()},
        headers={"Origin": "https://evil.test"},
    )
    assert foreign.status_code == 403


async def test_login_is_rate_limited(http):
    codes = [(await login(http, "hash=x")).status_code for _ in range(12)]
    assert codes[-1] == 429


async def test_dev_login_does_not_exist_in_production(http):
    response = await http.post("/v1/auth/dev", headers={"Origin": ORIGIN})
    assert response.status_code == 404


async def test_anonymous_and_csrf(http, api: Api):
    body = {"name": "Моя", "mode": "machine"}
    no_token = await api.call(
        "POST", "/exercises", json=body, headers={"X-CSRF-Token": ""}
    )
    assert no_token.json()["error"]["code"] == "auth.csrf"
    other_site = await api.call(
        "POST", "/exercises", json=body, headers={"Origin": "https://evil.test"}
    )
    assert other_site.json()["error"]["code"] == "auth.origin"
    await api.ok("POST", "/logout")
    http.cookies.clear()
    assert (await api.call("GET", "/me")).status_code == 401


async def test_revoked_cookie_is_dead(http, api: Api):
    cookie = dict(http.cookies)
    await api.ok("POST", "/logout")
    http.cookies.update(cookie)
    assert (await api.call("GET", "/me")).status_code == 401


async def test_somebody_elses_session_looks_missing(app, api: Api):
    session = await api.ok("POST", "/sessions", json={})
    engine = await app.state.dishka_container.get(AsyncEngine)
    async with engine.begin() as connection:
        stranger = uuid.uuid4()
        await connection.execute(
            text(
                "INSERT INTO owners (id, telegram_id, full_name, timezone, settings,"
                " created_at, updated_at)"
                " VALUES (:id, 7, 'x', 'Europe/Kyiv', '{}', now(), now())"
            ),
            {"id": stranger},
        )
        await connection.execute(text("UPDATE sessions SET owner_id = :id"), {"id": stranger})
    assert (await api.call("GET", f"/sessions/{session['id']}")).status_code == 404
    response = await api.call(
        "POST",
        f"/sessions/{session['id']}/events",
        json={"type": "cancel"},
        headers={"If-Match": '"1"'},
    )
    assert response.status_code == 404
