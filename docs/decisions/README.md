# Реестр решений (ADR)

Каждое значимое решение — продуктовое или техническое — фиксируется файлом `D-xxx-slug.md` по `_template.md`.
Решение не переписывается: если передумали — новый ADR со ссылкой `supersedes D-xxx`.

| ID | Решение | Статус |
|---|---|---|
| [D-001](D-001-skeleton-stack.md) | Стек из `_fullstack_skeleton` вместо SQLite + Vite | accepted |
| [D-002](D-002-revision-as-document.md) | Версия программы хранится документом | accepted |
| [D-003](D-003-telegram-login.md) | Вход: обмен initData на серверную сессию | accepted |
| [D-004](D-004-idempotent-writes.md) | Каждая запись выполняется один раз | accepted |
| [D-005](D-005-offline-queue.md) | Открытая тренировка живёт в очереди на телефоне | accepted |
| [D-006](D-006-shared-edge-proxy.md) | Общий Caddy для сайтов сервера | accepted |
| [D-007](D-007-import.md) | Импорт истории входит в первую версию | accepted |
