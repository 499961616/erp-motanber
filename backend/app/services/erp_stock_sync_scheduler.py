import threading

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.exc import ProgrammingError

from app.core.database import SessionLocal
from app.services.erp_stock_sync_service import execute_erp_stock_sync, list_enabled_erp_stock_sync_configs


ERP_SYNC_JOB_PREFIX = "erp-stock-sync:"
SYSTEM_OPERATOR_NAME = "系统定时任务"

scheduler = BackgroundScheduler(
    timezone="Asia/Shanghai",
    executors={"default": ThreadPoolExecutor(20)},
    job_defaults={"coalesce": True, "max_instances": 1},
)
_started = False
_start_lock = threading.Lock()


def start_erp_stock_sync_scheduler():
    global _started
    with _start_lock:
        if _started:
            return
        scheduler.start()
        _started = True
    refresh_erp_stock_sync_jobs()


def stop_erp_stock_sync_scheduler():
    global _started
    with _start_lock:
        if not _started:
            return
        scheduler.shutdown(wait=False)
        _started = False


def refresh_erp_stock_sync_jobs():
    if not _started:
        return

    for job in scheduler.get_jobs():
        if job.id.startswith(ERP_SYNC_JOB_PREFIX):
            scheduler.remove_job(job.id)

    db = SessionLocal()
    try:
        try:
            configs = list_enabled_erp_stock_sync_configs(db)
        except ProgrammingError:
            # The ERP sync module SQL patch may not be applied yet on an existing database.
            # Skip scheduler registration so the rest of the system can still boot normally.
            return
    finally:
        db.close()

    for config in configs:
        scheduler.add_job(
            run_scheduled_erp_stock_sync,
            trigger="interval",
            minutes=config.polling_interval_minutes,
            id=f"{ERP_SYNC_JOB_PREFIX}{config.id}",
            replace_existing=True,
            args=[config.id],
            coalesce=True,
            max_instances=1,
            misfire_grace_time=300,
        )


def run_scheduled_erp_stock_sync(config_id: int):
    db = SessionLocal()
    try:
        execute_erp_stock_sync(
            db,
            config_id=config_id,
            trigger_type="SCHEDULED",
            operator_id=None,
            operator_name=SYSTEM_OPERATOR_NAME,
        )
    finally:
        db.close()
