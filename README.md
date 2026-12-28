# ДЗ 6

Django + PostgreSQL. Регистрация, вход, профиль с аватаркой, создание вопросов и ответов.
Лайки и выбор правильного ответа работают без перезагрузки страницы.
Повторный клик снимает голос, противоположный — меняет его.

Добавлены поиск по вопросам, новые ответы без перезагрузки, письма автору
и кеш популярных тегов и пользователей.

В ДЗ6 nginx принимает запросы на http://localhost/, отдаёт статику и загрузки,
а страницы передаёт Django через Gunicorn с двумя воркерами.
[Результаты пяти замеров](benchmarks/README.md).

Отдельное WSGI-приложение показывает параметры запроса:

```bash
curl -d 'answer=one&answer=two' 'http://localhost:8081/?tag=python&tag=django'
```

Проверочная статика: http://localhost/sample.html.

## Запуск через Docker

Создать настройки:

```bash
cp .env.example .env.docker
```

В `.env.docker` задать свои `SECRET_KEY` и `POSTGRES_PASSWORD`,
поставить:

```dotenv
DB_HOST=db
DB_PORT=5432
REDIS_HOST=redis
EMAIL_HOST=maildev
CENTRIFUGO_API_URL=http://centrifugo:8000/api/publish
```

Также заменить `CENTRIFUGO_HTTP_API_KEY` и `CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY`.
Для каждого ключа можно получить случайную строку:

```bash
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

```bash
docker compose up --build
```

Сайт: http://localhost:8001/ . Миграции применяются при запуске.
Письма: http://localhost:1080/ — Maildev принимает их локально, на настоящую почту они не уходят.
Вместе с сайтом запускаются PostgreSQL, Redis, Celery worker, Celery beat и Centrifugo.

В другом терминале создать пользователя для админки:

```bash
docker compose exec web python manage.py createsuperuser
```

Админка: http://localhost:8001/admin/ .

Заполнить БД (сначала можно попробовать 10):

```bash
docker compose exec web python manage.py fill_db 10
```

Для объёма из ДЗ — `fill_db 10000`. Команда добавляет новые записи при каждом запуске.
На каждого пользователя создаётся 10 вопросов, 100 ответов, 200 голосов и один тег.
Вставки идут порциями по 5000.
Минимальный ratio — 2: с одним пользователем не хватает уникальных пар для 200 голосов.

Остановить: `docker compose down`. Данные сохраняются в volume PostgreSQL.

## Локальный запуск Django

Сначала настроить `.env.docker` и запустить сервисы по инструкции выше.
Скопировать `.env.docker` в `.env.local`, сохранив одинаковые пароли и ключи.
В `.env.local` заменить адреса:

```dotenv
DB_HOST=127.0.0.1
DB_PORT=55432
REDIS_HOST=127.0.0.1
EMAIL_HOST=127.0.0.1
CENTRIFUGO_API_URL=http://127.0.0.1:8003/api/publish
```

```bash
docker compose stop nginx web
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd web-edu
python manage.py migrate
python manage.py runserver 8001
```

Worker и beat продолжают работать в Docker. Сайт: http://localhost:8001/.
Файлы `.env.local` и `.env.docker` в Git не добавляются.

## Проверка

Зарегистрируйся на `/signup/`. В профиле можно поменять имя, email и аватар
(PNG/JPEG до 5 МБ). Создай вопрос и ответ, попробуй кнопки голосования.
Правильный ответ выбирает автор вопроса. Для проверки чужого пользователя можно
зарегистрировать второй аккаунт. Пользователи из `fill_db` не имеют пароля для входа.

На странице списка — 20 вопросов, на странице вопроса — 30 ответов.

Для новых ответов открой один вопрос в двух вкладках и отправь ответ в одной из них.
В другой он появится без обновления. На второй странице ответов вместо вставки будет уведомление.
Письмо автору появится в Maildev. Для поиска начни вводить текст в шапке.

## Как устроено ДЗ5

- `app/celery.py` — подключение Celery к Django.
- `app/settings.py` — настройки Redis, расписания задач, почты и Centrifugo.
- `questions/sidebar.py` — 10 популярных тегов за 3 месяца и 10 пользователей
  по рейтингу их лучшего вопроса или ответа за последние 7 дней. Данные берутся из кеша,
  а при его отсутствии — из БД. Кеш живёт 15 минут, beat обновляет его каждые 10 минут.
- `questions/tasks.py` — две задачи обновления кеша, отправка письма и публикация нового ответа.
- `questions/forms.py` — после сохранения ответа ставит задачи в очередь.
- `questions/realtime.py` — JWT для подключения к Centrifugo.
- `questions/views.py` — выдача подсказок поиска, токена и HTML нового ответа.
- `questions/managers.py` — полнотекстовый поиск PostgreSQL по заголовку и тексту.
  GIN-индекс описан в `questions/models.py` и создаётся миграцией.
- `questions/static/questions/js/search.js` — подсказки после паузы 350 мс при вводе.
- `questions/static/questions/js/realtime.js` — подписка на ответы конкретного вопроса.
  `centrifuge.js` — официальная клиентская библиотека centrifuge-js 5.8.0, рядом её лицензия.
- `questions/templates/questions/partials/answer.html` — одна карточка ответа
  для обычной страницы и обновлений через WebSocket.
- `centrifugo/config.json` — namespace `questions` для каналов вопросов.
- `docker-compose.yaml` — запуск всех сервисов.

Redis DB 0 хранит кеш, DB 1 — очередь задач, DB 2 — расписание beat.
WebSocket сообщает ID нового ответа, затем браузер получает карточку от Django.
Так права на голосование и выбор правильного ответа зависят от текущего пользователя.

## Страницы

- `/` — новые вопросы
- `/hot/` — популярные вопросы
- `/tag/<название>/` — вопросы по тегу; ссылки есть на сайте
- `/question/<id>/` — вопрос и ответы
- `/admin/` — управление данными
- `/ask/` — создание вопроса
- `/login/` — вход
- `/signup/` — регистрация
- `/logout/` — выход через POST
- `/profile/` — профиль

## Схема

![Схема базы данных](docs/schema.png)
