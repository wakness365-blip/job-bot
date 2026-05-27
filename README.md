# Job Bot для вакансий видеомонтажера

Простой Python-бот ищет вакансии на HeadHunter через официальный API hh.ru, фильтрует их под профиль Александра и отправляет подходящие варианты в Telegram.

## Что делает бот

- ищет вакансии по запросам про Reels, Shorts, TikTok, подкасты и удаленный видеомонтаж;
- оценивает вакансии от 0 до 10;
- отправляет в Telegram только варианты с оценкой 5 и выше;
- добавляет готовый текст отклика с портфолио;
- хранит уже отправленные вакансии в `sent_jobs.json`, чтобы не присылать дубли.

## Режим работы с HeadHunter

По умолчанию бот работает в fallback-режиме:

```env
USE_HH_API=false
```

В этом режиме бот не обращается к `api.hh.ru`, потому что HH API может стабильно возвращать `403 Forbidden`. Вместо этого он отправляет в Telegram готовое сообщение со ссылками на обычный поиск вакансий на сайте hh.ru.

Когда HH API снова станет доступен, можно попробовать включить API-режим:

```env
USE_HH_API=true
```

Для GitHub Actions поменяйте `USE_HH_API: "false"` на `USE_HH_API: "true"` в `.github/workflows/search_jobs.yml`. Если API снова вернет `403`, бот отправит предупреждение в Telegram и напишет подробности в лог GitHub Actions.

## Как создать Telegram-бота

1. Откройте Telegram.
2. Найдите бота `@BotFather`.
3. Напишите ему команду `/newbot`.
4. Придумайте имя бота.
5. Придумайте username бота, он должен заканчиваться на `bot`.
6. BotFather выдаст токен. Это и есть `TELEGRAM_BOT_TOKEN`.

Токен нельзя вставлять в код и нельзя публиковать в репозитории.

## Как получить TELEGRAM_CHAT_ID

1. Скопируйте `.env.example` в `.env`.
2. Вставьте токен в `.env`:

```env
TELEGRAM_BOT_TOKEN=ваш_токен
TELEGRAM_CHAT_ID=
```

3. Установите зависимости:

```bash
pip install -r requirements.txt
```

4. Откройте своего Telegram-бота и отправьте ему `/start`.
5. Запустите helper:

```bash
python get_chat_id.py
```

6. Скопируйте найденный `chat_id` в `.env`.

## Как запустить локально

После заполнения `.env`:

```bash
python main.py
```

Если токен или chat_id не указаны, скрипт остановится и напишет понятную ошибку.

## Как добавить Secrets в GitHub

1. Откройте репозиторий на GitHub.
2. Перейдите в `Settings`.
3. Откройте `Secrets and variables` -> `Actions`.
4. Нажмите `New repository secret`.
5. Добавьте два секрета:

```text
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID
```

Также можно добавить необязательный секрет для HeadHunter:

```text
HH_USER_AGENT
```

Рекомендуемое значение:

```text
r3nvio-job-bot/1.0 (contact: r3nvio@mail.ru)
```

Если `HH_USER_AGENT` не задан, скрипт использует это значение по умолчанию.

Значения берутся из Telegram BotFather и из `get_chat_id.py`.

## Как запустить GitHub Actions вручную

1. Откройте вкладку `Actions` в репозитории.
2. Выберите workflow `Search HH jobs`.
3. Нажмите `Run workflow`.
4. Дождитесь завершения запуска.

Если бот найдет новые подходящие вакансии, он отправит их в Telegram и обновит `sent_jobs.json`.

## Как работает автозапуск

Workflow запускается 3 раза в день по расписанию:

- утром;
- днем;
- вечером.

В GitHub Actions время в cron указано в UTC. При необходимости поменяйте строки `cron` в `.github/workflows/search_jobs.yml`.

## Как отключить автозапуск

Откройте `.github/workflows/search_jobs.yml` и удалите или закомментируйте блок:

```yaml
schedule:
  - cron: "0 6 * * *"
  - cron: "0 12 * * *"
  - cron: "0 18 * * *"
```

Ручной запуск через `workflow_dispatch` останется доступен.

## Как поменять поисковые запросы

Откройте `main.py` и измените список `SEARCH_QUERIES`.

Например, можно добавить:

```python
"монтаж подкастов удаленно",
```

## Как поменять фильтры

В `main.py` есть списки:

- `POSITIVE_KEYWORDS` - темы, которые делают вакансию подходящей;
- `NEGATIVE_KEYWORDS` - явные причины отсеять вакансию;
- `SCORING_RULES` - за что добавляются баллы;
- `PENALTY_RULES` - за что снимаются баллы.

Можно добавлять или удалять слова без изменения остального кода.

## Важные файлы

- `main.py` - основной поиск, фильтрация и отправка в Telegram;
- `get_chat_id.py` - помогает получить `TELEGRAM_CHAT_ID`;
- `sent_jobs.json` - список уже отправленных вакансий;
- `.env.example` - пример локальных переменных окружения;
- `.github/workflows/search_jobs.yml` - запуск в GitHub Actions.

## Безопасность

Не храните Telegram token и chat_id в коде. Для локального запуска используйте `.env`, для GitHub Actions используйте GitHub Secrets.
