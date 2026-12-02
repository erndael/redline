from celery import Celery

from journal_api.config import get_settings

celery_app = Celery(
    "journal_api",
    broker=get_settings().redis_url,
    include=["journal_api.tasks"],
)
celery_app.conf.task_ignore_result = True
