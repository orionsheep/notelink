from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "notelink",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)
celery_app.conf.task_track_started = True
celery_app.conf.task_always_eager = settings.inline_processing_enabled
celery_app.conf.task_eager_propagates = False
celery_app.conf.task_publish_retry = False
celery_app.conf.task_publish_retry_policy = {"max_retries": 0}
celery_app.conf.broker_connection_retry = False
celery_app.conf.broker_connection_retry_on_startup = False
celery_app.conf.broker_connection_timeout = 2
celery_app.conf.broker_connection_max_retries = 1
celery_app.conf.broker_transport_options = {
    "socket_connect_timeout": 1,
    "socket_timeout": 1,
    "retry_on_timeout": False,
}
celery_app.conf.result_backend_transport_options = {
    "socket_connect_timeout": 1,
    "socket_timeout": 1,
    "retry_on_timeout": False,
}
