import threading

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.exc import ProgrammingError

from app.core.database import SessionLocal
from app.services.order_service import run_transit_warehouse_config_sync
from app.services.system_settings_service import list_active_transit_warehouse_configs


TRANSIT_SYNC_JOB_PREFIX = "transit-warehouse-sync:"
SYSTEM_OPERATOR_NAME = "系统定时任务"

scheduler = BackgroundScheduler(timezone="Asia/Shanghai", executors={"default": ThreadPoolExecutor(20)}, job_defaults={"coalesce": False, "max_instances": 1})
_started = False
_start_lock = threading.Lock()


def start_transit_warehouse_sync_scheduler():
    global _started
    with _start_lock:
        if _started:
            return
        scheduler.start()
        _started = True
    refresh_transit_warehouse_sync_jobs()


def stop_transit_warehouse_sync_scheduler():
    global _started
    with _start_lock:
        if not _started:
            return
        scheduler.shutdown(wait=False)
        _started = False


def refresh_transit_warehouse_sync_jobs():
    if not _started:
        return

    for job in scheduler.get_jobs():
        if job.id.startswith(TRANSIT_SYNC_JOB_PREFIX):
            scheduler.remove_job(job.id)

    db = SessionLocal()
    try:
        try:
            configs = list_active_transit_warehouse_configs(db)
        except ProgrammingError:
            return
    finally:
        db.close()

    for config in configs:
        scheduler.add_job(
            run_scheduled_transit_warehouse_sync,
            trigger="interval",
            minutes=config.polling_interval_minutes,
            id=f"{TRANSIT_SYNC_JOB_PREFIX}{config.id}",
            replace_existing=True,
            args=[config.id],
            coalesce=False,
            max_instances=1,
            misfire_grace_time=300,
        )


def run_scheduled_transit_warehouse_sync(config_id: int):
    db = SessionLocal()
    try:
        config = next((item for item in list_active_transit_warehouse_configs(db) if item.id == config_id), None)
        if config is None:
            return
        run_transit_warehouse_config_sync(
            db,
            transit_config=config,
            trigger_type="AUTO",
            operator_id=None,
            operator_name=SYSTEM_OPERATOR_NAME,
        )
    finally:
        db.close()
