# Підхід (gymlog)

Дневник тренировок: Telegram Mini App для одного человека. Программы из любых дней, быстрый ввод у стойки, работа при потере сети, прогресс по упражнениям, замеры, импорт и экспорт.

```
backend/    # FastAPI, Clean Architecture, uv, Dishka, PostgreSQL, Alembic
frontend/   # Next.js 15, TypeScript strict, Tailwind 4, офлайн-очередь в IndexedDB
deploy/     # продовый compose, бэкапы, восстановление, инструкция
docs/       # спецификация (spec/), решения, словарь, worklog
scripts/    # e2e-проход в браузере, версия релиза
```

Правила для агентов — [CLAUDE.md](CLAUDE.md). Этапы — [docs/product/delivery-plan.md](docs/product/delivery-plan.md).

## Запуск локально

Нужны Docker, uv, Node 22 и доступ к `personal-core`. Это закрытый пакет автора с общим каркасом бэкенда (базовые классы, конверт ответов, DI), поэтому без доступа к нему бэкенд не соберётся. Код открыт для чтения.

```bash
make setup   # зависимости, .env, git-хуки
make up      # Postgres → миграции → backend :8000 + frontend :3000
```

Откройте http://localhost:3000. Telegram не нужен: `backend/config/.env` включает вход на loopback (`APP_ENV=dev`, `APP_DEV_LOGIN=True`). Данные лежат в локальной базе и с сервером не связаны.

Готовая программа для пробы — `docs/spec/example.json`, тело запроса `POST /v1/programs`. Проще собрать свою в конструкторе.

## Проверки

```bash
make lint typecheck test   # быстрые
make test-full             # плюс HTTP-тесты на базе gymlog_test
make db-reset up           # пустая база для прохода в браузере (СТИРАЕТ локальные данные)
make e2e                   # в другом терминале
```

### Проверка в браузере

`make e2e` проходит путь целиком на экране 360 px: конструктор, подход одним нажатием, таймер, потеря сети, потерянный ответ сервера, перезагрузка, конфликт двух окон, замена, завершение, прогресс, импорт, экспорт. Снимки экранов — в `/tmp/gymlog-shots`.

## Миграции

```bash
make migrations msg="add_goals_table"   # создать, затем прочитать файл глазами
make migrate                            # применить локально
```

На сервере миграции применяются при старте backend, а перед обновлением CI делает копию базы.

## Сервер, Telegram, бэкапы

[deploy/README.md](deploy/README.md)
