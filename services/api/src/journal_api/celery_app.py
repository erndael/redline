from celery import Celery

from journal_api.config import get_settings

settings = get_settings()

celery_app = Celery(
    "journal_api",
    broker=settings.redis_url,
    include=["journal_api.tasks"],
)
celery_app.conf.task_ignore_result = True
celery_app.conf.broker_transport_options = {
    "socket_timeout": settings.redis_timeout_seconds,
    "socket_connect_timeout": settings.redis_timeout_seconds,
}
