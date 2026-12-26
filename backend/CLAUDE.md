# CLAUDE.md — Gymlog

Контракт между разработчиком и AI-агентом о том, как писать и поддерживать код в этом репозитории.
Правила уровня монорепо — контракт с фронтендом, комментарии, коммиты — в корневом [`../CLAUDE.md`](../CLAUDE.md); этот файл — только про backend-слой.

> Правило №0: **если что-то не описано здесь — найди каноничный пример в репозитории и копируй его, а не изобретай новый паттерн.** Если паттерна нет — спроси у пользователя.

---

## 1. Назначение

- **Что это:** Щоденник тренувань: Telegram Mini App
- **Скоуп:** уточняется по мере развития проекта.

---

## 2. Стек и инструменты

| Назначение | Инструмент |
|---|---|
| Язык / runtime | Python 3.12 |
| Пакетный менеджер | **uv** (`pyproject.toml` + `uv.lock`, НЕ `requirements.txt`) |
| Таск-раннер | **Taskfile** (`task <target>`) |
| Веб-фреймворк | FastAPI + Uvicorn |
| DI | Dishka |
| Линтер / форматтер | ruff + ruff-format |
| Типы | mypy |
| Тесты | pytest (+pytest-asyncio, режим auto) |
| БД / миграции | PostgreSQL 16 + SQLAlchemy 2 (async) + advanced-alchemy + Alembic |
| Общий framework-слой | **personal-core[postgres]** @ v0.7.0 — внешний пакет (git-зависимость через uv, см. `[tool.uv.sources]` в `pyproject.toml`), не часть этого репозитория |

**Запреты:**
- Не добавляй новые зависимости без явного запроса пользователя.
- Не вводи параллельный инструмент того же класса (второй линтер, второй ORM и т.п.).
- Окружение и зависимости — только через **uv** (`uv sync`, `uv add`/`uv remove`, `uv run`). Никакого `pip install` напрямую.
- Не форкай `core/` обратно в этот репозиторий. Если чего-то не хватает в `personal-core` — расширяй сам пакет (отдельный репозиторий) и обнови зависимость, а не дублируй код здесь.

---

## 3. Команды разработки

Все типовые операции — через Taskfile. Агент **должен** использовать именно эти команды:

```bash
task setup:setup    # первичная настройка (init + venv + uv sync + .env + hooks)
task docker:up-d    # запустить окружение (app + postgres)
task docker:down    # остановить
task run            # запустить API локально без Docker
task ci:lint        # pre-commit: ruff, mypy, bandit, gitleaks, codespell
task ci:test        # юнит-тесты
task ci:test-full   # все тесты
task db:migrate     # применить миграции
task db:migrations -- "описание"   # создать новую миграцию (autogenerate)
task db:show        # текущая ревизия БД
task ci:upgrade     # обновить зависимости (uv lock --upgrade && uv sync) + Claude-плагины
```

Если команды нет — добавь её в соответствующий `scripts/taskfile/*.yaml` вместе с фичей.

---

## 4. Структура и слои

```
src/gymlog/
├── domain/          # Сущности, enums, доменные ошибки. Ноль внешних зависимостей.
├── application/     # Use-cases (commands/queries), интерфейсы (Protocol), сервисы.
├── infrastructure/  # Реализации репозиториев, таблицы, миграции.
├── presentation/    # HTTP-контроллеры.
└── main/            # Сборка приложения: DI, конфиг, фабрика app.
```

Framework-слой (`personal_core`: базовые сущности, DTO, exception-иерархия,
Dishka-провайдеры, generic Alchemy-репозитории) — внешний пакет
(`personal-core`, git-зависимость через uv), не часть этого дерева. Расширяй
его в отдельном репозитории, не форкай обратно сюда.

### Правило зависимостей (строгое)

```
presentation → application ← infrastructure
                   ↑
                domain
```

- `domain/` не импортирует ничего из других слоёв (кроме `personal_core.domain`).
- `application/` импортирует только `domain/` и `personal_core`. Никаких `from ...infrastructure import`.
- `infrastructure/` **реализует** интерфейсы, объявленные в `application/interfaces/`.
- `presentation/` вызывает только use-cases из `application/`, не дёргает репозитории напрямую.
- `personal_core` — общий framework-слой без бизнес-логики; его можно импортировать из любого слоя.

---

## 5. Каноничный пример: справочник упражнений

Канон — справочник упражнений (`Exercise`): самый короткий срез через все слои.

1. Сущность: `src/gymlog/domain/entities/exercise.py`
2. Enum: `src/gymlog/domain/enums/training.py`
3. Интерфейс репозитория: `src/gymlog/application/interfaces/repositories/exercise.py`
4. Command: `src/gymlog/application/interactors/api/commands/save_exercise.py`
5. Query: `src/gymlog/application/interactors/api/queries/list_exercises.py`
6. View (JSON-совместимый ответ use-case): `src/gymlog/application/views/exercise.py`
7. Регистрация в DI: `src/gymlog/application/ioc.py`, `src/gymlog/infrastructure/ioc.py`
8. Таблица и маппинг: `src/gymlog/infrastructure/postgres/tables/training.py`
9. Реализация репозитория: `src/gymlog/infrastructure/postgres/repositories/exercise.py`
10. Контроллер: `src/gymlog/presentation/controllers/api/v1/exercises.py`
11. Миграция: `task db:migrations -- "add_<entity>_table"`
12. Тесты: правила — `tests/unit/domain/`, use-case и контроллер вместе — `tests/integrational/`

**Любая запись** проходит через `MutationGuard.run(ctx, action)`: он блокирует
строку владельца, проверяет ключ повтора и коммитит изменение вместе с ответом
(D-004). Свой `commit()` в таких командах не нужен.

---

## 6. LLM

Не используется: анти-скоуп первой версии (`docs/product/vision.md`).

---

## 7. Конвенции

- **Envelope ответа:** `{"success": true, "data": ..., "meta": {...}}` — эндпоинты возвращают `ResponseStruct`/`*PaginationStruct` из `personal_core.presentation.responses`, `response_model` — `ResponseDTO[...]` / `PaginatedResponseDTO[...]`.
- **Ошибки:** только подклассы `AppException` (`personal_core.exceptions`) с `code` (machine-readable), `message`, `status`. Формат ответа: `{"success": false, "error": {"code", "message", "details", "fields"}}`. Никаких голых `HTTPException` из use-cases.
- **DTO:** наследуй `personal_core.presentation.dto.DTO` (camelCase-алиасы). Доменные сущности из контроллеров не возвращаются напрямую в схемах — только через DTO/response_model.
- **Сессии:** `ICommandSession` для команд (с `commit()` внутри Command), `IQuerySession` для запросов (autocommit). `commit()` — только внутри Command. Репозитории дневника и читают, и пишут через `ICommandSession`: одна единица работы на запрос.
- **Роутеры:** `AppRouter` (`personal_core.presentation.router`) — даёт DI через Dishka и документацию ошибок через параметр `exceptions=[...]`.
- **Типизация всего**, современный синтаксис (`str | None`, `list[str]`). Docstrings в стиле Google на английском.
- **Импорты:** абсолютные от корня пакета, по одному на строку (ruff isort force-single-line).
- **Логирование:** `logging.getLogger(__name__)`, никаких `print`.

---

## 8. Тестирование

- Правила домена — юнит-тесты без базы (`tests/unit/domain/`).
- Use-cases и контроллеры — HTTP-тесты на настоящем PostgreSQL (`tests/integrational/`): свои репозитории не мокаем. База берётся из `POSTGRES_*`, её имя обязано заканчиваться на `_test`, перед каждым тестом она очищается.
- Структура тестов зеркалит структуру кода.
- Перед коммитом: `task ci:lint && task ci:test` — зелёные.

---

## 9. Миграции

- Только autogenerate: `task db:migrations -- "осмысленное_имя"`, затем проверь файл глазами.
- Backward-compatibility: сначала nullable-колонка, потом backfill, потом NOT NULL.
- Enum-поля — настоящие PostgreSQL ENUM (alembic-postgresql-enum отслеживает изменения).

---

## 10. Работа с агентом

1. Перед изменением — прочитай файл целиком и соседние модули.
2. Минимальные изменения: не переписывай файл, если просили починить одну функцию.
3. Не создавай новые абстракции без ≥2 реальных кейсов использования (YAGNI).
4. Запрещено молча менять зависимости, конфиги, миграции, CI.
5. Если непонятно — спроси, а не угадывай.
6. Нетривиальные решения — короткий комментарий `# why:`.
7. Удаляй за собой: временные файлы, отладочные принты, неиспользованные импорты.
