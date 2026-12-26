"""Browser walkthrough of the hall on a phone-sized screen.

Needs a running dev stack with an empty database (see README, "Перевірка в браузері"):

    uv run --no-project --with playwright python scripts/e2e/walkthrough.py

Checks the parts that unit tests cannot see: input without a keyboard, the
timer, a lost connection, a reopened app, a conflict, no sideways scrolling.
"""

import os
import re
import sys
from datetime import date
from datetime import timedelta
from pathlib import Path

from playwright.sync_api import Page
from playwright.sync_api import expect
from playwright.sync_api import sync_playwright

BASE = os.environ.get("E2E_BASE", "http://localhost:3000")
SHOTS = Path(os.environ.get("E2E_SHOTS", "/tmp/gymlog-shots"))
EVENTS = "**/api/backend/v1/sessions/*/events"


def shot(page: Page, name: str) -> None:
    """Save a picture and check that nothing sticks out sideways."""
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"{name}.png"))
    extra = page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    assert extra <= 0, f"{name}: the page is {extra}px too wide"



def small_targets(page: Page) -> list[str]:
    """Visible buttons and links smaller than 44x44 CSS px."""
    return page.evaluate(
        """() => [...document.querySelectorAll('button, a, input, select')]
          .filter(e => e.offsetParent && !e.closest('.sr-only') && !e.classList.contains('sr-only'))
          .map(e => { const t = e.tagName === 'INPUT' ? (e.closest('label') ?? e) : e;
                      const r = t.getBoundingClientRect();
                      return [e.getAttribute('aria-label') || e.textContent.slice(0, 30), r.width, r.height]; })
          .filter(([, w, h]) => w < 43.5 || h < 43.5).map(x => x.join(' '))"""
    )


def add_exercise(page: Page, query: str, name: str) -> None:
    page.get_by_role("button", name="Додати вправу").click()
    page.get_by_role("searchbox").fill(query)
    page.get_by_role("dialog").get_by_role("button", name=name).first.click()


def build_program(page: Page) -> None:
    page.goto(BASE)
    page.get_by_role("button", name="Скласти програму").click()
    page.get_by_label("Назва програми").fill("Full Body")
    add_exercise(page, "жим лежачи", "Жим лежачи Груди · Штанга")
    page.get_by_placeholder("3 × 8–12").fill("3 x 12")
    page.get_by_label("Вага, кг").fill("65")
    page.get_by_role("button", name="Застосувати").click()
    expect(page.get_by_label("підхід 2, вага")).to_have_value("65")
    shot(page, "builder")
    assert not small_targets(page), small_targets(page)
    add_exercise(page, "планка", "Планка Прес")
    page.get_by_role("button", name="+ День").click()
    add_exercise(page, "гравитрон", "Підтягування в гравітроні")
    page.get_by_role("button", name="Активувати").click()
    expect(page.get_by_text("Наступний день")).to_be_visible()
    shot(page, "today")


def confirm(page: Page) -> None:
    page.get_by_role("button", name="Готово", exact=True).click()


def train(page: Page, context) -> None:
    page.get_by_role("button", name="Почати тренування").click()
    expect(page.get_by_role("heading", name="A", exact=True)).to_be_visible()
    shot(page, "hall")
    assert not small_targets(page), small_targets(page)

    confirm(page)  # exactly as planned: one tap, no keyboard
    expect(page.get_by_text("Збережено")).to_be_visible()
    timer = page.get_by_role("timer")
    expect(timer).to_contain_text(re.compile(r"01:[23]\d"))
    page.get_by_role("button", name="+30 с").click()
    expect(timer).to_contain_text(re.compile(r"01:5\d"))
    shot(page, "rest")

    context.set_offline(True)
    page.get_by_role("button", name="Підхід 2, повтори: менше").click()
    page.get_by_role("button", name="Підхід 2, повтори: менше").click()
    confirm(page)
    page.get_by_role("textbox", name="Підхід 3, вага").fill("60")
    page.get_by_role("textbox", name="Підхід 3, повтори").fill("8")
    confirm(page)
    expect(page.get_by_text("Не надіслано 2")).to_be_visible()
    shot(page, "offline")
    context.set_offline(False)

    # The answer is lost after the server has already applied the event.
    page.route(EVENTS, lost_answer, times=1)
    expect(page.get_by_text("Збережено")).to_be_visible(timeout=20_000)
    page.reload()
    page.get_by_role("button", name="Жим лежачи").click()
    for text in ("65×12", "65×10", "60×8"):
        expect(page.get_by_text(text, exact=True).first).to_be_visible()


def lost_answer(route) -> None:
    route.fetch()
    route.abort()


def conflict(page: Page, context) -> None:
    other = context.new_page()
    other.goto(page.url)
    other.get_by_role("button", name="Нотатка", exact=True).first.click()
    other.get_by_role("textbox", name="Нотатка").fill("з іншого вікна")
    other.get_by_role("button", name="Зберегти").click()
    expect(other.get_by_text("Збережено")).to_be_visible()
    other.close()
    confirm(page)
    expect(page.get_by_text("Яку версію лишити?")).to_be_visible()
    shot(page, "conflict")
    page.get_by_role("button", name="Додати мої дії до серверних").click()
    expect(page.get_by_text("Збережено")).to_be_visible()
    expect(page.get_by_text("з іншого вікна")).to_be_visible()


def replace_and_finish(page: Page) -> None:
    page.get_by_role("button", name="Замінити").click()
    page.get_by_role("searchbox").fill("скручування")
    page.get_by_role("dialog").get_by_role("button", name="Скручування Прес").first.click()
    page.get_by_role("textbox", name="Підхід 1, повтори").fill("20")
    confirm(page)
    page.get_by_role("button", name="Завершити", exact=True).click()
    shot(page, "finish")
    page.get_by_role("dialog").get_by_role("button", name=re.compile("ропустити решту|^Завершити")).last.click()
    expect(page.get_by_text("Тренування збережено.")).to_be_visible(timeout=10_000)
    shot(page, "summary")
    page.get_by_role("button", name="Перенести результати в план").click()
    expect(page.get_by_text("65×12 → 65×10")).to_be_visible()
    shot(page, "carry-over")
    page.get_by_role("button", name="Закрити").click()
    page.get_by_role("button", name="На головну").click()
    expect(page.get_by_role("heading", name="B", exact=True)).to_be_visible()


def look_around(page: Page) -> None:
    page.goto(f"{BASE}/progress")
    expect(page.get_by_role("img", name=re.compile("Найбільша вага"))).to_be_visible()
    shot(page, "progress")
    page.get_by_role("button", name="Таблиця").click()
    expect(page.get_by_text("65×12 · 65×10 · 60×8").first).to_be_visible()
    shot(page, "table")
    page.get_by_role("button", name="Тижні", exact=True).click()
    expect(page.get_by_text("Занять, мета 3")).to_be_visible()
    shot(page, "weeks")
    page.get_by_role("button", name="Заміри").click()
    page.get_by_role("button", name="Додати замір").click()
    page.get_by_label("Маса, кг").fill("79,4")
    page.get_by_role("button", name="Зберегти").click()
    expect(page.get_by_text("за 1 з 7 днів")).to_be_visible()
    shot(page, "body")
    for path in ("history", "programs", "settings", "exercises", "import"):
        page.goto(f"{BASE}/{path}")
        page.wait_for_load_state("networkidle")
        shot(page, path)
        assert not small_targets(page), (path, small_targets(page))


def import_history(page: Page) -> None:
    day = date.today() - timedelta(days=7)
    text = f"Вправа;План;{day:%d.%m}\nЖим лёжа;3x12;50х10, 55х8, 8\nМоя тяга;3x10;40x10\n"
    page.goto(f"{BASE}/import")
    page.get_by_label("Обрати файл").set_input_files(
        {"name": "history.csv", "mimeType": "text/csv", "buffer": text.encode()}
    )
    expect(page.get_by_text("вагу не підтверджено")).to_be_visible()
    page.get_by_label("Рік для дат без року").fill(str(day.year))
    page.get_by_role("switch").click()
    page.get_by_role("button", name="Моя тяга Оберіть вправу").click()
    page.get_by_role("searchbox").fill("горизонтального блока")
    page.get_by_role("dialog").get_by_role("button", name="Тяга горизонтального").click()
    shot(page, "import-preview")
    page.get_by_role("button", name="Додати в історію: 2").click()
    expect(page.get_by_text("Додано: 1 тренування")).to_be_visible()
    page.goto(f"{BASE}/progress")
    expect(page.get_by_text("50×10")).to_be_visible()
    shot(page, "progress-two-points")
    with page.expect_download() as download:
        page.goto(f"{BASE}/settings")
        page.evaluate("navigator.canShare = undefined")
        page.get_by_role("button", name="CSV у ZIP").click()
    assert download.value.suggested_filename.endswith(".zip")


def first_weight(page: Page) -> None:
    page.get_by_role("textbox", name="Підхід 1, вага").fill("45")
    confirm(page)
    page.get_by_role("button", name="Взяти 45 кг").click()
    expect(page.get_by_role("textbox", name="Підхід 2, вага")).to_have_value("45")


def main() -> int:
    """Walk through at 360 px in the dark theme and re-check 390 px in light."""
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("E2E_CHANNEL"))
        context = browser.new_context(
            viewport={"width": 360, "height": 740},
            device_scale_factor=2,
            has_touch=True,
            color_scheme="dark",
            locale="uk-UA",
            timezone_id="Europe/Kyiv",
        )
        context.set_default_timeout(8000)
        # Outside Telegram its SDK is not needed, and it may be unreachable.
        context.route("https://telegram.org/**", lambda route: route.abort())
        page = context.new_page()
        problems: list[str] = []
        page.on("pageerror", lambda error: problems.append(str(error)))
        try:
            build_program(page)
            train(page, context)
            conflict(page, context)
            replace_and_finish(page)
            look_around(page)
            import_history(page)
            page.emulate_media(color_scheme="light")
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(BASE)
            page.get_by_role("button", name="Почати тренування").click()
            expect(page.get_by_role("heading", name="B", exact=True)).to_be_visible()
            shot(page, "hall-light")
            first_weight(page)
        except Exception:
            page.screenshot(path=str(SHOTS / "failure.png"))
            raise
        assert not problems, problems
        browser.close()
    print("walkthrough passed, screenshots in", SHOTS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
