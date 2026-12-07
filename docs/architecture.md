# Architecture

**Request Flow:**
```text
Client (Browser | CLI) -> Nginx -> FastAPI (backend; metrics middleware; "api" docker container) ->
-> Certain Router -> Dependency (authorization) -> DAO (role, session, user, vault; using SQLAlchemy 2.0) ->
-> PostgreSQL
```

**Frontend:**
- `/frontend/src/assets/` — статические ресурсы (изображения, иконки, логотипы)
- `/frontend/src/hooks/` — переиспользуемые React-хуки
- `/frontend/src/layouts/` — общие каркасы страниц (`BaseLayout.jsx`, `HeaderLayout.jsx`, `FooterLayout.jsx`)
- `/frontend/src/pages/` — страницы
- `/frontend/src/utils/` — вспомогательные утилиты и валидаторы
- `/frontend/src/App.jsx` — корневой компонент и маршрутизация (`react-router-dom`)
- `/frontend/src/main.jsx` — точка входа React-приложения

**Backend:**
- `/backend/core/` — настройки БД, путей, логов
  - `/backend/core/settings.py` — настройка путей + класс с переменными окружения + глобальные переменные (переменные для класса задаются через `.env` и `docker-compose.yml`)
  - `/backend/core/database.py` — настройка БД, сессий (async PostgreSQL)
  - `/backend/core/logger.py` — настройка логирования
- `/backend/dao/*.py` — Data Access Objects (классы, которые принимают сессию в качестве аргумента и с её помощью выполняют свои методы и запросы в БД)
- `/backend/metrics/` — логика сбора и хранения метрик (в разработке)
- `/backend/models/` — модели таблиц и связей
- `/backend/password_manager/` — логика работы с паролями (обрезанный CLI-клиент; нужен для воспроизведения функционала CLI на сайте)
- `/backend/schemas/` — схемы Pydantic и `dataclass`
- `/backend/services/` — функциональная логика
  - `/backend/services/cookies.py` — работа с cookies
  - `/backend/services/jwt_service.py` — работа с токенами JWT
  - `/backend/services/secrets.py` — хэширование, проверка + `DekFernet`

**Разделение Routes на `api` и `web`:**
- `API` — для CLI-клиента и запросов, которые не требуют взаимодействия с cookies (токены находятся в соответствующих заголовках)
- `WEB` — отдельные routes для браузера и работы с cookies

Следовательно:
- `/backend/dependencies.py` — файл с общими dependencies
- `/backend/api_dependencies.py` — dependencies только для `api`
- `/backend/web_dependencies.py` — dependencies только для `web`

**Project Root:**
- `/frontend/` — React frontend
- `/nginx/` — настройка `nginx.conf` + SSL
- `/scripts/` — скрипты (`deploy.sh`, `start_api.sh` и т. д.)
- `/tests/` — тесты
- `/main.py` — FastAPI app lifespan + initialization

**Others:**
- `/PASSWORDS_DATA/` — папка для работы `/backend/password_manager/`
- `.example-env` — пример переменных среды