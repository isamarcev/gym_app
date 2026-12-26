# Дневник на сервере

Общий Caddy (отдельный стек) → сеть `edge` → frontend (Next.js) → backend (FastAPI) → PostgreSQL. Рядом сервис `backup`. Наружу стек портов не открывает.

В примерах поддомен `gym.example.com`, папка на сервере `/opt/gymlog`.

## Первый запуск

### 1. Бот

1. В [@BotFather](https://t.me/BotFather): `/newbot`, сохраните токен. Он попадёт только в `.env` на сервере.
2. Узнайте свой числовой Telegram id, например у [@userinfobot](https://t.me/userinfobot).

### 2. Общий Caddy

На сервере нужны A-запись поддомена, внешняя сеть `docker network create edge` и Caddy в этой сети с блоком `reverse_proxy gymlog:3000`.

### 3. GitHub

Добавьте в **Settings → Secrets and variables → Actions**:

| Тип | Имя | Значение |
|---|---|---|
| Secret | `PERSONAL_CORE_DEPLOY_KEY` | read-only ключ к `personal-core` |
| Secret | `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` | SSH-доступ к серверу |
| Variable | `DEPLOY_ENABLED` | `true` включает сборку образов и выкладку. Образы из публичного репозитория могут стать публичными, а внутри бэкенда лежит `personal-core`: сначала проверьте видимость пакетов |
| Variable | `DEPLOY_PATH` | необязательно, по умолчанию `/opt/gymlog` |

Создайте environment `prod` (**Settings → Environments**), секреты `DEPLOY_*` в него не кладите: они перекроют секреты репозитория.

### 4. Сервер

`.env` должен появиться **до** первого релиза:

```bash
sudo mkdir -p /opt/gymlog && sudo chown $USER /opt/gymlog
cd /opt/gymlog
nano .env          # содержимое deploy/.env.example
chmod 600 .env
```

`IMAGE_PREFIX` — `ghcr.io/<владелец>/<репозиторий>` строчными буквами. `DOMAIN` совпадает с адресом в общем Caddy.

Доступ к образам: CI скачивает образы со своим временным токеном. Для ручного `docker compose pull`, если он отвечает `denied`, выполните `docker login ghcr.io` с токеном `read:packages`.

### 5. Релиз

```bash
git remote add origin git@github.com:OWNER/REPO.git
git push -u origin main
```

CI прогонит тесты, выпустит версию, соберёт образы и запустит стек. Проверка на сервере:

```bash
cd /opt/gymlog && docker compose ps      # backend и db-postgres — healthy
curl -I https://gym.example.com          # 200
```

В обычном браузере сайт покажет «Відкрийте застосунок через бота». Так и должно быть.

### 6. Кнопка в Telegram

В @BotFather: `/mybots` → ваш бот → **Bot Settings** → **Menu Button** → **Configure menu button** → `https://gym.example.com`, название «Щоденник».

### 7. Проверка на телефоне

- [ ] Кнопка меню открывает дневник, вход проходит сам.
- [ ] С чужого аккаунта вход отклоняется.
- [ ] Тема совпадает с темой Telegram, верх экрана не перекрыт кнопками Telegram.
- [ ] При вводе веса активная строка видна над клавиатурой, есть запятая.
- [ ] Системная кнопка «Назад» возвращает на предыдущий экран.
- [ ] Таймер верен после блокировки экрана на минуту.
- [ ] Авиарежим: два подхода, свернуть, развернуть, включить сеть. Появляется «Збережено», подходов ровно два.
- [ ] Закрытие с неотправленными действиями спрашивает подтверждение.
- [ ] Экспорт сохраняет файл.

## Смена токена бота

В @BotFather: `/revoke`, новый токен впишите в `BOT_TOKEN` в `.env` на сервере, затем `cd /opt/gymlog && docker compose up -d`.

## Бэкапы

Сервис `backup` делает копию при старте и каждую ночь в 03:30, хранит 7 дневных и 4 недельные в `BACKUP_DIR`. CI снимает копию перед каждым обновлением.

```bash
docker compose exec backup sh /scripts/backup.sh once     # копия сейчас, например перед импортом
docker compose logs --tail=5 backup                       # когда была последняя
```

**Копия вне сервера.** Диск сервера копию не спасёт, поэтому забирайте её к себе. Файл шифруется на вашем компьютере:

```bash
GYMLOG_SSH=deploy@<сервер> deploy/pull-backup.sh ~/Backups/gymlog
```

Пароль храните в менеджере паролей: без него копия бесполезна. Для запуска по расписанию положите его в файл с правами 600 и укажите `GYMLOG_PASS_FILE`.

## Відновлення

Копия разворачивается в **новую** базу рядом с рабочей. Рабочая не меняется.

```bash
cd /opt/gymlog
docker compose exec backup ls /backups
docker compose exec backup sh /scripts/restore.sh /backups/daily-20261226-033000.dump gymlog_restored
```

Скрипт покажет число тренировок, подходов, программ и замеров в обеих базах. Если восстановленная подходит, переключитесь на неё:

```bash
docker compose stop backend
sed -i 's/^POSTGRES_DB=.*/POSTGRES_DB=gymlog_restored/' .env
docker compose up -d
```

Зашифрованную копию со своего компьютера сначала расшифруйте и положите в `BACKUP_DIR`:

```bash
openssl enc -d -aes-256-cbc -pbkdf2 -in FILE.dump.enc -out FILE.dump
```

## Если обновление не удалось

Миграции не откатываются сами. Восстановите копию `manual-*`, снятую перед обновлением, как описано выше, и вместе с `POSTGRES_DB` верните прежний образ: `TAG=v<прошлая версия>` в `.env`.

## Диагностика

| Что видно | Причина |
|---|---|
| 502 на поддомене | Стек дневника не запущен или frontend не в сети `edge`: `docker network inspect edge` |
| backend перезапускается | `docker compose logs backend`. При старте проверяются `BOT_TOKEN`, `ALLOWED_TELEGRAM_ID` и https |
| «Немає доступу» в Telegram | `ALLOWED_TELEGRAM_ID` — не ваш id |
| «Запит з чужого джерела» | `DOMAIN` не совпадает с адресом, который открывает бот |
| «Сесія застаріла» сразу после открытия | Часы сервера отстают: `timedatectl` |
