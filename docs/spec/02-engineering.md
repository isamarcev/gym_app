# Реализация и контракты

## Предлагаемый стек

Python, FastAPI, Pydantic, SQLAlchemy 2, Alembic, SQLite на постоянном локальном диске сервера. Один процесс API, короткие транзакции, WAL, foreign_keys=ON на каждом соединении, busy_timeout. React + TypeScript + Vite, TanStack Query, IndexedDB для очереди, Recharts. Статическая сборка и /api/v1 на одном HTTPS-домене. Docker Compose, существующий reverse proxy. Отдельная очередь задач и Redis пока не нужны.

Разделить доменную логику, сценарии приложения, хранилище и транспорт. Расчёты в одном месте на сервере, клиент получает результаты и охват. Генерировать типы TS по OpenAPI. MCP использует тот же API. Фиксировать зависимости lock-файлами.

## Модель хранения

Идентификаторы UUID. Моменты UTC, календарные даты отдельно. Массу в БД хранить целым числом граммов, окружности в мм, время в секундах. API принимает десятичные строки кг и см через Decimal, лишнюю точность отклонять. Поля ниже задают смысл, дополни FK, CHECK, NOT NULL, индексы и служебные даты.

| Сущность | Содержимое |
|---|---|
| owner, auth_session | Уникальный telegram_id (64 бита), timezone, настройки, хеш сессии, expires_at, revoked_at |
| exercise_variant | owner_id, название, aliases, equipment_key, mode, count_mode, step_g, archived_at. Смена единиц или снаряда создаёт вариант |
| program, revision | owner_id, state, active_revision_id. В версии номер, цель, даты, rounds_target, weekly_target, опубликована ли. Уникальная активная программа на владельца |
| day, item, planned_set | FK к версии через родителя, position на каждом уровне. День, упражнение с альтернативами и временем, подход с kind, load_g, reps_min/max/target, seconds, rest_s, rir_target |
| round, slot | Номер круга, программа, день со стабильным ключом между версиями, статус pending/done/skipped, session_id. Структурные изменения списка дней только со следующего круга |
| session | owner_id, slot_id nullable, revision_id, day_key, status, started_at, ended_at, timezone, note, wellbeing, knee_note, version, неизменяемый plan_snapshot JSON со схемой версии |
| session_item | session_id, исходный ключ, variant_id и снимок названия/единиц, position, replaces_item_id, note |
| set_entry | item_id, planned_set_key nullable, position, kind warmup/work/cardio, status pending/done/skipped/replaced, draft JSON, actual JSON nullable, confirmed_at. Уникальный исходный подход внутри сессии |
| measurement | owner_id, local_date, metric_key, value_int, unit, note. Уникальность по владельцу, дате и метрике |
| mutation, audit, proposal | Ключ повтора, хеш запроса и результат. Журнал исправлений с actor и временем. Предложение ИИ с base_version, patch, сроком и статусом |

Схема нагрузки mode = bar_total (гриф включён), plates_only (только блины), pair_each (за одну из двух), machine (одна конкретная машина), assistance (противовес), bodyweight, timed, cardio. Для одностороннего упражнения count_mode = per_side, явно подписать повторы на сторону и исключить из тоннажа MVP. Для timed/cardio нужны целые секунды > 0, для остальных целые повторы > 0. Вес ≥ 0, для bodyweight отсутствует. Для неизвестного веса требовать явную отметку load_unknown, иначе отклонить пустой вес в силовом подходе с нагрузкой. RIR необязателен, целое 0–10, включая 0. Запретить min > max и цель вне диапазона. Неизвестные данные импорта хранить в промежуточной области до разбора.

## API под /api/v1

JSON, ключи snake_case. Все коллекции принадлежат текущему владельцу. Идентификаторы другого владельца дают 404. История с курсором, лимит 1–100. Не отдавать ORM-объекты напрямую.

| Метод и путь | Контракт |
|---|---|
| POST /auth/telegram, POST /logout, GET /me | init_data → cookie и CSRF, отзыв, профиль |
| GET/POST /exercises, PATCH /exercises/{id} | Поиск q, создание, правка названия, архив |
| GET/POST /programs, GET /programs/{id} | Список, создание по example.json, чтение с версией |
| POST /programs/{id}/revisions, POST /programs/{id}/actions | Полный новый шаблон, команды activate, archive, next_round, skip_slot, undo_skip с параметрами |
| GET /today | active_session, next_slot, available_days, weekly_summary |
| POST /sessions, GET /sessions/{id}, GET /sessions | Старт по slot_id либо свободный, продолжение, история с from/to и variant_id |
| POST /sessions/{id}/events | Один типизированный event за запрос, возвращает version и изменённые данные |
| GET/PUT /measurements | Период либо upsert набора значений одной даты |
| GET /stats/weekly, /stats/exercise, /stats/comparison | Период, при необходимости variant_id, min_reps или day_key. Значения, единицы, охват, ссылки на сессии |
| GET /export?format=json или csv | Версионированный JSON без секретов либо ZIP с CSV по сущностям, UTF-8, защита текстовых ячеек от формул |

example.json — тело создания черновика. exercise_key разрешать в справочнике владельца, при отсутствии создать из переданного описания в той же транзакции. При несовместимом mode вернуть 422. Сервер выдаёт стабильные ключи дней, упражнений и строк, сохраняет их при редактировании.

События edit_draft, confirm_set, undo_set, skip_set, add_set, add_item, reorder_items, replace_item, finish, cancel, correct_result. Для новых элементов UUID создаёт клиент. Пример подтверждения с заголовками Idempotency-Key (UUID) и If-Match (текущая версия в кавычках).

~~~json
{"type":"confirm_set","set_id":"52073a76-27f0-4144-ac09-85f3cab87cc0","actual":{"load_kg":"65","reps":10,"rir":1}}
~~~

pending → done только через confirm_set с полным actual. undo_set возвращает pending, очищает actual, сохраняет ввод как draft. Для skipped/replaced actual=null. finish с skip_remaining=false отклонять при pending, с true атомарно пропустить остаток, завершить и закрыть слот. cancel не расходует слот. После finish допустим только correct_result с причиной и аудитом, пересчитать статистику. Никогда не переписывать снимок.

## Надёжность

- Один активный session на владельца через частичный уникальный индекс. Конкурентный старт возвращает 409 и ссылку на текущую. Публикация новой версии не меняет открытую сессию. При активной сессии запретить закрытие круга и смену программы.
- Каждая бизнес-запись имеет Idempotency-Key. В транзакции сначала проверить повтор по owner и ключу, включая метод, путь и хеш тела. Идентичный повтор вернуть с прежним результатом даже при старом If-Match. Другой payload с тем же ключом — 409. Для существующего агрегата далее проверить версию атомарно, при конфликте 412. Записать изменение, новую версию и ответ вместе.
- После онлайн-старта сохранить снимок и локальную очередь в IndexedDB для owner/session. Сначала надёжно поставить действие в очередь, затем обновить UI. Отправлять строго по порядку с подтверждённой версией. При таймауте повторить тот же запрос, при 401 переавторизоваться, при 412 остановиться, показать обе версии и запросить выбор. Не затирать локальный ввод при refetch. При ошибке хранилища показать предупреждение. Очистить локальные данные после синхронизации и выхода, перед выходом с очередью предупредить.
