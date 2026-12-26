"""Program, workout, statistics and import end to end (acceptance 1-7, 10)."""

import asyncio
import base64
import copy
import io
import json
import uuid
import zipfile
from datetime import date
from datetime import timedelta
from pathlib import Path

import openpyxl

from tests.integrational.conftest import TOKEN
from tests.integrational.conftest import Api

EXAMPLE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "example.json").read_text()
)
TODAY = date.today()
PERIOD = {
    "from": (TODAY - timedelta(days=60)).isoformat(),
    "to": (TODAY + timedelta(days=1)).isoformat(),
}


async def activate(api: Api, body: dict = EXAMPLE) -> dict:
    program = await api.ok("POST", "/programs", json=body)
    return await api.ok(
        "POST", f"/programs/{program['id']}/actions", json={"action": "activate"}
    )


async def start_next(api: Api) -> dict:
    today = await api.ok("GET", "/today")
    return await api.ok("POST", "/sessions", json={"slot_id": today["nextSlot"]["id"]})


def as_request(program: dict) -> dict:
    """What the builder sends back after reading a program."""
    body = {
        k: copy.deepcopy(program[k])
        for k in ("name", "goal", "startsOn", "endsOn", "roundsTarget", "weeklyTarget")
    }
    body["days"] = copy.deepcopy(program["days"])
    for day in body["days"]:
        day.pop("estimatedSeconds")
    return {**body, "baseRevision": program["revisionNo"]}


async def test_plan_fact_and_history_survive_a_new_revision(api: Api):
    program = await activate(api)
    session = await start_next(api)
    bench = session["items"][1]
    assert bench["name"] == "Жим лежачи"
    assert all(s["actual"] is None for i in session["items"] for s in i["sets"])

    for row, (kg, reps) in zip(
        bench["sets"], [("65", 12), ("65", 10), ("60", 8)], strict=True
    ):
        session = await api.confirm(session, row, kg, reps)
    refused = await api.call(
        "POST",
        f"/sessions/{session['id']}/events",
        json={"type": "finish"},
        headers={"If-Match": f'"{session["version"]}"'},
    )
    assert refused.json()["error"]["code"] == "session.has_pending"
    session = await api.event(session, {"type": "finish", "skip_remaining": True})
    assert session["status"] == "finished"

    edited = as_request(program)
    for row in edited["days"][0]["items"][1]["sets"]:
        row["loadKg"] = "62.5"
    updated = await api.ok("POST", f"/programs/{program['id']}/revisions", json=edited)
    assert updated["revisionNo"] == 2
    assert updated["days"][0]["key"] == program["days"][0]["key"]

    stored = await api.ok("GET", f"/sessions/{session['id']}")
    rows = stored["items"][1]["sets"]
    assert [r["planned"]["loadKg"] for r in rows] == ["65"] * 3
    assert [(r["actual"]["loadKg"], r["actual"]["reps"]) for r in rows] == [
        ("65", 12), ("65", 10), ("60", 8),
    ]
    stats = await api.ok(
        "GET", "/stats/exercise",
        params={**PERIOD, "variantId": bench["variantId"], "minReps": 10},
    )
    point = stats["points"][0]
    assert (point["volumeKg"], point["bestLoadKg"]) == ("1910", "65")
    today = await api.ok("GET", "/today")
    assert today["nextSlot"]["dayName"] == "B"
    assert today["weeklySummary"]["sessions"] == 1
    assert today["weeklySummary"]["workSets"] == 3

    repeat = await api.ok(
        "POST", "/sessions",
        json={"programId": program["id"], "dayKey": program["days"][0]["key"]},
    )
    previous = repeat["items"][1]["previous"]
    assert [s["reps"] for s in previous["sets"]] == [12, 10, 8]
    assert repeat["items"][1]["sets"][0]["draft"]["loadKg"] == "62.5"


async def test_repeat_of_the_same_request_is_one_fact(api: Api):
    await activate(api)
    session = await start_next(api)
    row = session["items"][0]["sets"][0]
    key = str(uuid.uuid4())
    body = {
        "type": "confirm_set",
        "set_id": row["id"],
        "actual": {"load_kg": "50", "reps": 12, "rir": 0},
    }
    first = await api.event(session, body, **{"Idempotency-Key": key})
    again = await api.event(session, body, **{"Idempotency-Key": key})
    assert first == again
    assert again["version"] == 2
    assert again["items"][0]["sets"][0]["actual"]["rir"] == 0

    url = f"/sessions/{session['id']}/events"
    other_body = {**body, "actual": {"load_kg": "55", "reps": 12}}
    reused = await api.call(
        "POST", url, json=other_body, headers={"Idempotency-Key": key, "If-Match": '"2"'}
    )
    assert reused.status_code == 409
    stale = await api.call(
        "POST", url, json={"type": "cancel"}, headers={"If-Match": '"1"'}
    )
    assert (stale.status_code, stale.json()["error"]["details"]) == (412, {"current": 2})

    finish_key = str(uuid.uuid4())
    finish = {"type": "finish", "skip_remaining": True}
    done = await api.event(first, finish, **{"Idempotency-Key": finish_key})
    assert done == await api.event(first, finish, **{"Idempotency-Key": finish_key})


async def test_concurrent_repeats_and_starts(api: Api):
    key = str(uuid.uuid4())
    twins = await asyncio.gather(
        *(
            api.call("POST", "/sessions", json={}, headers={"Idempotency-Key": key})
            for _ in range(4)
        )
    )
    assert {r.status_code for r in twins} == {201}
    assert len({r.json()["data"]["id"] for r in twins}) == 1
    second = await api.call("POST", "/sessions", json={})
    assert second.status_code == 409
    assert second.json()["error"]["details"]["session_id"] == twins[0].json()["data"]["id"]


async def test_round_free_session_replace_and_skip(api: Api):
    program = await activate(api)
    actions = f"/programs/{program['id']}/actions"
    exercises = await api.ok("GET", "/exercises", params={"q": "горизонтального"})
    free = await api.ok("POST", "/sessions", json={})
    blocked = await api.call("POST", actions, json={"action": "archive"})
    assert blocked.json()["error"]["code"] == "session.active"
    item_id, set_id = str(uuid.uuid4()), str(uuid.uuid4())
    free = await api.event(
        free,
        {
            "type": "add_item",
            "item_id": item_id,
            "variant_id": exercises[0]["id"],
            "set_ids": [set_id],
        },
    )
    free = await api.confirm(free, {"id": set_id}, "40", 10)
    await api.event(free, {"type": "finish"})
    today = await api.ok("GET", "/today")
    assert today["nextSlot"]["dayName"] == "A"

    session = await start_next(api)
    squat = session["items"][0]
    session = await api.confirm(session, squat["sets"][0], "50", 12)
    new_item = str(uuid.uuid4())
    session = await api.event(
        session,
        {
            "type": "replace_item",
            "item_id": squat["id"],
            "new_item_id": new_item,
            "variant_id": exercises[0]["id"],
            "set_ids": [str(uuid.uuid4()), str(uuid.uuid4())],
        },
    )
    assert [s["status"] for s in session["items"][0]["sets"]] == [
        "done", "replaced", "replaced",
    ]
    card = session["items"][1]
    assert (card["id"], card["replacesItemId"]) == (new_item, squat["id"])
    assert card["sets"][0]["draft"]["loadKg"] == "40", "own previous weight, not squat's"
    session = await api.event(session, {"type": "cancel"})
    today = await api.ok("GET", "/today")
    assert today["nextSlot"]["dayName"] == "A", "a canceled workout keeps the day open"

    open_round = await api.call("POST", actions, json={"action": "next_round"})
    assert open_round.json()["error"]["code"] == "round.open"
    for slot in today["availableDays"]:
        await api.ok("POST", actions, json={"action": "skip_slot", "slotId": slot["id"]})
    first = today["availableDays"][0]["id"]
    await api.ok("POST", actions, json={"action": "undo_skip", "slotId": first})
    await api.ok("POST", actions, json={"action": "skip_slot", "slotId": first})
    assert (await api.ok("GET", "/today"))["roundComplete"] is True
    await api.ok("POST", actions, json={"action": "next_round"})
    today = await api.ok("GET", "/today")
    assert (today["program"]["currentRound"], today["nextSlot"]["dayName"]) == (2, "A")


async def test_day_removed_mid_round_is_still_trainable(api: Api):
    program = await activate(api)
    edited = as_request(program)
    removed = edited["days"].pop(0)
    await api.ok("POST", f"/programs/{program['id']}/revisions", json=edited)
    session = await start_next(api)
    assert (session["name"], session["dayKey"]) == ("A", removed["key"])
    stale = await api.call("POST", f"/programs/{program['id']}/revisions", json=edited)
    assert stale.status_code == 412


async def test_mode_mismatch_and_bad_plan(api: Api):
    body = copy.deepcopy(EXAMPLE)
    body["days"][0]["items"][0]["mode"] = "machine"
    response = await api.call("POST", "/programs", json=body)
    assert (response.status_code, response.json()["error"]["code"]) == (
        422, "exercise.mode_mismatch",
    )
    body = copy.deepcopy(EXAMPLE)
    body["days"][0]["items"][0]["sets"][0]["reps_target"] = 20
    assert (await api.call("POST", "/programs", json=body)).status_code == 422
    body = copy.deepcopy(EXAMPLE)
    body["days"][0]["items"][0]["sets"][0]["load_kg"] = 50.5
    assert (await api.call("POST", "/programs", json=body)).status_code == 422


async def test_correction_is_audited_and_export_is_clean(api: Api):
    await activate(api)
    session = await start_next(api)
    row = session["items"][0]["sets"][0]
    session = await api.confirm(session, row, "500", 12)
    session = await api.event(
        session, {"type": "finish", "skip_remaining": True, "note": "=HYPERLINK()"}
    )
    session = await api.event(
        session,
        {
            "type": "correct_result",
            "set_id": row["id"],
            "actual": {"load_kg": "50", "reps": 12},
            "reason": "зайвий нуль",
        },
    )
    assert session["items"][0]["sets"][0]["actual"]["loadKg"] == "50"
    raw = (await api.call("GET", "/export")).text
    document = json.loads(raw)
    correction = document["corrections"][0]
    assert correction["before"]["load_g"] == 500_000
    assert correction["reason"] == "зайвий нуль"
    for secret in (TOKEN, api.csrf, "token_hash", "telegram"):
        assert secret not in raw
    archive = zipfile.ZipFile(
        io.BytesIO((await api.call("GET", "/export", params={"format": "csv"})).content)
    )
    assert "'=HYPERLINK()" in archive.read("sessions.csv").decode("utf-8-sig")
    assert len(archive.read("sets.csv").splitlines()) == 1 + 8


async def test_measurements_and_comparison(api: Api):
    for days, kg in ((6, "80.0"), (0, "79.4")):
        await api.ok(
            "PUT", "/measurements",
            json={
                "date": (TODAY - timedelta(days=days)).isoformat(),
                "values": [{"metric": "body_mass", "value": kg}],
            },
        )
    await api.ok(
        "PUT", "/measurements",
        json={
            "date": TODAY.isoformat(),
            "values": [
                {"metric": "body_mass", "value": "79.4"},
                {"metric": "waist", "value": "84.5"},
                {"metric": "custom:Біцепс", "value": "35"},
            ],
        },
    )
    data = await api.ok("GET", "/measurements", params=PERIOD)
    assert len(data["items"]) == 4
    assert data["massAverage"][-1] == {
        "date": TODAY.isoformat(), "averageKg": "79.7", "days": 2,
    }
    program = await activate(api)
    session = await start_next(api)
    session = await api.confirm(session, session["items"][1]["sets"][0], "65", 12)
    await api.event(session, {"type": "finish", "skip_remaining": True})
    table = await api.ok(
        "GET", "/stats/comparison",
        params={**PERIOD, "dayKey": program["days"][0]["key"]},
    )
    assert [c["plannedDone"] for c in table["columns"]] == [1]
    cell = table["rows"][1]["cells"][session["id"]]
    assert (len(cell["plan"]), len(cell["sets"]), cell["restS"]) == (3, 1, 90)
    page = await api.ok("GET", "/sessions", params={"limit": 1})
    assert (len(page["items"]), page["nextCursor"]) == (1, None)


async def test_import_preview_apply_repeat_and_revert(api: Api):
    book = openpyxl.Workbook()
    sheet = book.active
    past, future = TODAY - timedelta(days=5), TODAY + timedelta(days=5)
    sheet.append(["Вправа", "План", past.strftime("%d.%m.%Y"), future.strftime("%d.%m.%Y")])
    sheet.append(["Жим лёжа", "3×12", "50х10, 55х8, 8", "60×8"])
    sheet.append(["Гравитрон", "3×10", "45×10 · 50×10", None])
    sheet.append(["Щось невідоме", "", "10×10", None])
    buffer = io.BytesIO()
    book.save(buffer)
    upload = {
        "filename": "Набор массы.xlsx",
        "contentBase64": base64.b64encode(buffer.getvalue()).decode(),
    }
    preview = await api.ok("POST", "/imports", json=upload)
    assert (await api.ok("GET", "/sessions"))["items"] == [], "a preview is not history"
    matched = {e["name"]: e["variantId"] for e in preview["exercises"]}
    assert matched["Жим лёжа"]
    assert matched["Гравитрон"]
    assert matched["Щось невідоме"] is None
    mapping = [{"name": n, "variantId": v} for n, v in matched.items()]

    async def apply(batch: dict) -> dict:
        return await api.ok(
            "POST", f"/imports/{batch['id']}/apply",
            json={"mapping": mapping, "acceptInherited": True},
        )

    done = await apply(preview)
    assert done["result"]["sessions"] == 1
    assert sorted(x["reason"] for x in done["result"]["leftOut"]) == [
        "future_date", "unknown_exercise",
    ]
    session = (await api.ok("GET", "/sessions"))["items"][0]
    assert (session["source"], session["localDate"]) == ("import", past.isoformat())

    again = await apply(await api.ok("POST", "/imports", json=upload))
    assert again["result"]["sessions"] == 0
    started = await api.ok("POST", "/sessions", json={})
    ids = {"item_id": str(uuid.uuid4()), "set_ids": [str(uuid.uuid4())]}
    started = await api.event(
        started, {"type": "add_item", "variant_id": matched["Жим лёжа"], **ids}
    )
    assert [s["reps"] for s in started["items"][0]["previous"]["sets"]] == [10, 8, 8]
    await api.ok("POST", f"/imports/{preview['id']}/revert")
    assert (await api.ok("GET", "/sessions"))["items"] == []
