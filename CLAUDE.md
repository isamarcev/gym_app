# CLAUDE.md — Gymlog (монорепо)

Контракт между разработчиком и AI-агентом: Щоденник тренувань: Telegram Mini App. Здесь —
устройство монорепо и правила на стыке frontend ↔ backend. Слоевые правила
живут рядом с кодом, бизнес-знания — в `docs/`:

- Бэкенд: [`backend/CLAUDE.md`](backend/CLAUDE.md) — Clean Architecture, слои,
  стиль, тесты. **Читай перед любой работой в `backend/`.**
- Фронтенд: [`frontend/CLAUDE.md`](frontend/CLAUDE.md) — дизайн-токены,
  слои компонентов, API-клиент. **Читай перед любой работой в `frontend/`.**
- Продукт и фичи: [`docs/README.md`](docs/README.md) — карта документации.
  Что за продукт и для кого — `docs/product/vision.md`; поведение фич —
  `docs/features/F-xxx.md`. Здесь это не дублируется.

> Правило №0: если что-то не описано — найди каноничный пример в репозитории и
> копируй его, а не изобретай новый паттерн. Нет паттерна — спроси пользователя,
> а не решай молча.

---

## 1. Документация — источник правды

Иерархия истины при конфликте:
`docs/product/vision.md` > `docs/features/F-xxx.md` > код > память агента.

- Поведение фичи определяется её файлом `docs/features/F-xxx.md`. Код разошёлся
  со спекой → сначала обновляется спека (осознанно) или чинится код.
  Молчаливых расхождений нет.
- Имена доменных сущностей — только из `docs/product/glossary.md`.
- Значимые решения фиксируются как `docs/decisions/D-xxx.md`; решения из чата,
  не попавшие в ADR, считаются непринятыми.
- Анти-скоуп (`vision.md`) — жёсткая граница: то, что там исключено, не
  реализуется без нового ADR.

## 2. Протокол сессии (обязателен для всех агентов)

**Старт:** прочитать последнюю запись `docs/worklog/` (раздел «Дальше») и файл
фичи в работе.
**Финиш:** дописать worklog (сделано / решено / открытые вопросы / дальше —
конкретным первым шагом), обновить F-xxx при изменении поведения, создать
D-xxx при принятом решении. Сессия без записи в worklog не считается
завершённой.

---

## 3. Структура монорепо

```
gymlog/
├── backend/    # FastAPI, Clean Architecture, uv, PostgreSQL, Alembic, Dishka
├── frontend/   # Next.js 15 (App Router, TS, Tailwind 4) + галерея /dev/screens
├── docs/       # Бизнес-знания: vision, фичи, решения, worklog (см. docs/README.md)
├── Makefile    # оркестрация обоих сервисов (make setup / make up)
└── README.md
```

Границы ответственности жёсткие: **бизнес-логика, интеграции и данные — на
бэкенде; презентация и контент — на фронтенде**. Фронтенд не знает про БД и
не видит секретов; бэкенд не знает про вёрстку.

---

## 4. Контракт frontend ↔ backend

- Браузер **никогда** не ходит на бэкенд напрямую. Все API-вызовы идут
  same-origin через rewrites Next.js (`/api/backend/*` → бэкенд, см.
  `frontend/next.config.ts`). Поэтому не нужен CORS и достаточно одного
  публичного туннеля для демо. Правила rewrites — по одному на endpoint
  (генерическое `:path*` ломается на trailing slash: Next срезает, FastAPI
  требует).
- Формат ответов API унифицирован: конверт `{ success, data, meta }` (см.
  `personal_core.presentation.responses`, внешний пакет — см.
  `backend/CLAUDE.md`). Запросы/ответы — camelCase DTO; внутри бэкенда —
  snake_case.
- Ошибки — доменные исключения бэкенда, замапленные на HTTP-коды. Фронтенд
  различает `400/422` (проблема ввода) и `5xx` (техническая ошибка).
- Контракт версионируется префиксом `/v1`. Ломающие изменения — новая версия.

---

## 5. Каноничный пример: справочник упражнений (оба стека)

Бэкенд:

Канон — справочник упражнений (`Exercise`): самый короткий срез через все слои.

1. Сущность: `backend/src/gymlog/domain/entities/exercise.py`
2. Enum: `backend/src/gymlog/domain/enums/training.py`
3. Интерфейс репозитория: `backend/src/gymlog/application/interfaces/repositories/exercise.py`
4. Command: `backend/src/gymlog/application/interactors/api/commands/save_exercise.py`
5. Query: `backend/src/gymlog/application/interactors/api/queries/list_exercises.py`
6. View (JSON-совместимый ответ use-case): `backend/src/gymlog/application/views/exercise.py`
7. Регистрация в DI: `backend/src/gymlog/application/ioc.py`, `backend/src/gymlog/infrastructure/ioc.py`
8. Таблица и маппинг: `backend/src/gymlog/infrastructure/postgres/tables/training.py`
9. Реализация репозитория: `backend/src/gymlog/infrastructure/postgres/repositories/exercise.py`
10. Контроллер: `backend/src/gymlog/presentation/controllers/api/v1/exercises.py`
11. Миграция: `task db:migrations -- "add_<entity>_table"`
12. Тесты: правила — `backend/tests/unit/domain/`, use-case и контроллер вместе — `backend/tests/integrational/`

**Любая запись** проходит через `MutationGuard.run(ctx, action)`: он блокирует
строку владельца, проверяет ключ повтора и коммитит изменение вместе с ответом
(D-004). Свой `commit()` в таких командах не нужен.

Фронтенд:

1. API-модуль: `frontend/src/lib/diary.ts` — по функции на endpoint, через `lib/api.ts`
2. Wire-типы: `frontend/src/lib/types.ts` — зеркало `presentation/controllers/api/v1/fields.py`
3. Экран: `frontend/src/components/screens/TodayScreen.tsx` — чистая презентация
4. Контейнер: `frontend/src/components/containers/TodayContainer.tsx` — загрузка и действия
5. Роут: `frontend/src/app/page.tsx`
6. Фикстуры и галерея: `frontend/src/lib/fixtures/diary.ts`, `frontend/src/components/dev/registry.tsx`

Открытая тренировка устроена иначе: действия идут через офлайн-очередь
`frontend/src/lib/sync/` (D-005). Правила сессии живут в
`backend/src/gymlog/domain/entities/session.py`; `lib/sync/reducer.ts` лишь
предсказывает ответ сервера и меняется вместе с ними.

---

## 6. Комментарии в коде (общая конвенция для обоих слоёв)

Цель: код читается сам, комментарии дороги (токены при работе ИИ, шум при
чтении).

1. Комментарий объясняет **почему**, никогда — **что**. `# increment counter`
   — запрещено.
2. Никаких нарративных комментариев процесса («now we create the service»,
   «step 3»), декоративных разделителей `# ====`, комментариев-заголовков
   секций.
3. Docstring — одна строка, Google-стиль, английский; только на публичных
   интерфейсах, интеракторах и неочевидных функциях. Не пересказывать
   сигнатуру: типы уже в аннотациях.
4. Не оставлять закомментированный код — на то git.
5. `TODO` только со ссылкой:
   `# TODO(F-004): attach discount once D-012 accepted`.
   TODO без ID — замечание на ревью.
6. Неочевидный инвариант или workaround — комментировать обязательно, со
   ссылкой на D-xxx/внешний источник.
7. Языки: код, комментарии, коммиты — английский; `docs/` — русский;
   интерфейс, сообщения об ошибках и каталог упражнений — украинский.

## 7. Коммиты

Conventional commits со ссылкой на фичу/решение:
`feat(F-003): add order status filter`,
`docs(D-004): record pagination decision`.
Один коммит — одна смысловая единица.

Тип коммита определяет версию: semantic-release на push в `main` считает
`fix:` → patch, `feat:` → minor, `BREAKING CHANGE` → major, создаёт тег
`vX.Y.Z`, GitHub Release и CHANGELOG.md, бампает версию в
`pyproject.toml`/`uv.lock`/`__init__.py` (`scripts/update_version.py`).
`docs:`/`chore:`/`refactor:` релиз не создают — не занижай тип коммита,
если изменение должно доехать до релиза.

---

## 8. Команды (монорепо)

Оркестрация обоих сервисов — через корневой `Makefile`:

```bash
make setup      # инструменты + зависимости backend (uv) и frontend (npm) + .env
make up         # Postgres в Docker → миграции → backend :8000 + frontend :3000
make down       # остановить Docker-сервисы
make lint       # линт бэкенда как в CI
make test       # юнит-тесты бэкенда
make test-full  # все тесты бэкенда, HTTP-часть на отдельной базе gymlog_test
make e2e        # проход по приложению в браузере (нужны make up и пустая база)
make typecheck  # mypy бэкенда + tsc фронтенда
make build      # прод-сборка фронтенда
```

Команды конкретного слоя (миграции, mypy, pre-commit) — в
`backend/Taskfile.yaml` и `backend/CLAUDE.md`.

---

## 9. Правила для агента (в дополнение к слоевым)

1. **Определи слой до правки.** Работаешь в `backend/` — сначала читай
   `backend/CLAUDE.md`. Работаешь в `frontend/` — `frontend/CLAUDE.md`.
   Меняешь поведение продукта — сначала `docs/features/F-xxx.md`.
2. **Минимальные изменения.** Не переписывай файл целиком ради одной правки,
   не «улучшай по дороге» вне скоупа задачи.
3. **Не ломай контракт.** Правка формата ответа, DTO или префикса версии
   затрагивает обе стороны — синхронизируй их в одном PR.
4. **Секреты и ключи — только на бэкенде.** Любой код, который тянет их на
   клиент, — стоп и переспроси.
5. **Не добавляй зависимости, не трогай миграции, конфиги, CI и `.env`**
   без явного запроса.
6. **Непонятно — спроси, а не угадывай.**
7. **Документ живой.** Разошёлся с кодом — обнови его в том же PR
   (и docs — по протоколу §2).
