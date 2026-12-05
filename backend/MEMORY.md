1801-baseline-migration — Alembic baseline migration (citext only), old 20240101000000_initial.py deleted, env.py updated with settings.DATABASE_URL and echo=False. Changed: 0001_baseline.py created, 20240101000000_initial.py deleted, env.py modified.

1802-frontend-security-headers — CSP and HSTS headers in next.config.js, middleware.ts created with nonce and matcher exclusions, experimental.serverComponentsExternalPackages removed. Changed: middleware.ts created, next.config.js modified, env.py partially adjusted.

1803-logging-flat-json — structlog-based flat JSON formatting with service name, UTC timestamps, request_id redaction, sensitive-key sanitization across backend, worker, beat, uvicorn, sqlalchemy, celery. Added SERVICE_NAME env vars in docker-compose.yml, rewrote logging.py and main.py middleware, added comprehensive unit tests in test_logging.py. Changed: logging.py rewritten, main.py middleware updated, docker-compose.yml modified, test_logging.py rewritten.

1804-ruff-configuration — ruff.toml pyproject config: ignore = ["EXE002"] under [tool.ruff.lint], extend-immutable-calls under [tool.ruff.lint.flake8-bugbear] confirmed. Changed: pyproject.toml modified.
