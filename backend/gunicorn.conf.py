"""Gunicorn configuration for production."""

import multiprocessing

# Server configuration
bind = "0.0.0.0:8000"
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
timeout = 30
keepalive = 2

# Logging
accesslog = "-"
errorlog = "-"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %D "%(b)s"'

# Process management
pidfile = "/tmp/gunicorn.pid"
proc_name = "nasah_trades"

# Graceful shutdown
graceful_timeout = 30
timeout = 30

# Security
limit_request_line = 4096
limit_request_fields = 100
limit_request_field_size = 8190

# Preloading
preload_app = True

# Resource limits
max_requests = 1000
max_requests_jitter = 100
