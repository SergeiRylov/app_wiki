# app_wiki

**simple wiki app** — Django‑приложение для вики, оформленное как отдельный pip‑пакет.

## 📋 Возможности

- Статьи (`Article`) с поддержкой иерархии через `django-mptt`.
- В форме создания статьи пункт «-» в поле родительской статьи создаёт статью верхнего уровня без родителя.
- Пункт «Переместить» открывает выбор нового родителя, включая верхний уровень. Ветка переносится целиком, ID страницы и ссылки сохраняются. Сама статья, её потомки и неактивные статьи недоступны для выбора. Перенос доступен активным сотрудникам (`is_staff`), записывается в историю версий и сохраняет вложения. Повторное сохранение того же родителя не создаёт версию; изменение дерева и версии выполняется атомарно. Параллельные переносы сериализуются блокировкой узлов на PostgreSQL; другие операции изменения дерева должны использовать совместимую блокировку.
- Изображения (`Image`), привязанные к статьям и пользователям.
- Интеграция с `django.contrib.admin` (включая `django-mptt-admin`).
- Namespace `app_wiki` для URL и шаблонов — не конфликтует с другими приложениями.
- Поддержка i18n (переводы в `locale/`).
- Настройки через `settings.app_wiki_*` с разумными значениями по умолчанию.

## 📦 Установка

Требуется Python >=3.12. Пакет зависит от `app_base`; совместная интеграция проверена на Django 6.1.3 с PostgreSQL 16.15.

### Из GitHub (рекомендуется)

В `requirements.txt` вашего проекта добавьте:

```txt
app_base @ git+https://github.com/SergeiRylov/app_base.git
app_wiki @ git+https://github.com/SergeiRylov/app_wiki.git
```

Затем:

```bash
pip install -r requirements.txt
```

## Быстрый старт

### 1. Добавьте приложение в `INSTALLED_APPS`

```python
INSTALLED_APPS = [
    # ...
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Зависимости app_wiki
    "mptt",
    "django_mptt_admin",
    "app_base.apps.app_baseConfig",
    # Само приложение
    "app_wiki.apps.app_wikiConfig",
]
```

### 2. Подключите URL

В корневом `urls.py`:

```python
from django.urls import include, path

urlpatterns = [
    # ...
    path("app_wiki/", include("app_wiki.urls")),
]
```

### 3. Примените миграции

```bash
python manage.py migrate
```

### 4. Проверьте

```bash
python manage.py check
```

Откройте `/app_wiki/` в браузере.



## Frontend-зависимости и сборка

Markdown-редактор `markdown-text-editor` подключается локально из npm-пакета,
аналогично frontend-зависимостям `app_base`. На момент обновления последняя
стабильная версия — **2.0.0**; точные версии зависимостей закреплены в
`src/app_wiki/static/package-lock.json`.

Перед сборкой Python-пакета или запуском `collectstatic` установите ресурсы
через Node.js/npm:

```bash
cd src/app_wiki/static
npm ci --ignore-scripts
```

CSS и standalone JS подключаются из `node_modules/markdown-text-editor/dist/`.
Статика включается в Python-пакет; Node.js нужен для подготовки ресурсов,
но не для работы редактора в браузере. Старая ручная копия в `app_wiki/vendor/`
больше не используется.

## Изменения в 0.0.5

- Добавлены создание статей верхнего уровня и перенос ветки с сохранением ссылок, вложений и истории изменений.
- Исправлены навигация между корневыми статьями и подключение компонентов поиска из `app_base`.
- Markdown-редактор подключён из локальных npm-ресурсов вместо CDN.
- Уточнены требования: Python >=3.12 и `app_base>=0.0.12,<0.1`.

## Локализация

Переводы хранятся в `app_wiki/locale/`. Чтобы скомпилировать их после установки:

```bash
python manage.py compilemessages
```


## Лицензия

MIT. См. [LICENSE](LICENSE).
