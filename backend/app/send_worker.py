"""The process that sends what was accepted (ADR-213).

    python -m app.send_worker

Runs beside the app, from the same code or image, and starts `SEND_WORKERS`
worker processes (2 unless set). One that ends is started again. Without this
process a send is accepted and waits.

It creates and changes nothing in the database's structure: it waits until the
app has brought that up to date (ADR-181), so the two may start in any order.

Asked to stop (SIGTERM, Ctrl-C), a worker finishes the person it is handing
over and leaves the rest of its portion to the next worker. `--stop-with-parent`
ends it when the process that started it is gone, for local work.
"""
from app.local_env import load_local_env

load_local_env()

import logging  # noqa: E402
import multiprocessing  # noqa: E402
import os  # noqa: E402
import signal  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

logger = logging.getLogger("send_worker")

#: How long an idle worker waits before it looks at the queue again.
IDLE_SECONDS = 1.0
#: How long before a worker that ended is started again, and before the next
#: look at a database that is not ready.
RESTART_SECONDS = 2.0
DEFAULT_WORKERS = 2


def worker_count() -> int:
    """`SEND_WORKERS`: how many portions go out at the same time."""
    value = (os.environ.get("SEND_WORKERS") or "").strip()
    if not value:
        return DEFAULT_WORKERS
    if not value.isdigit() or int(value) < 1:
        raise SystemExit(f"SEND_WORKERS must be a whole number of at least 1, not {value!r}")
    return int(value)


def database_ready() -> bool:
    """Whether the app has brought the database to the structure this code
    needs. Only reads: on an empty database, creating is the app's part."""
    from sqlalchemy import inspect

    from app import schema_migrations
    from app.database import SessionLocal, engine

    try:
        if not inspect(engine).has_table(schema_migrations.SchemaMigrationDB.__tablename__):
            return False
        with SessionLocal() as db:
            return not schema_migrations.pending(db)
    except Exception as error:
        logger.warning("the database does not answer yet (%s)", type(error).__name__)
        return False


def _logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(processName)s %(name)s: %(message)s")


def run_worker(parent: int) -> None:
    """One worker process: works until it is told to stop or its parent is gone."""
    _logging()
    told = []
    signal.signal(signal.SIGTERM, lambda *_: told.append(True))
    signal.signal(signal.SIGINT, lambda *_: told.append(True))

    def stopping() -> bool:
        return bool(told) or os.getppid() != parent

    from app import schema_migrations

    schema_migrations.import_all_models()
    from app.delivery.queue import ConnectionLost, Worker, worker_session
    from app.delivery.service import Stopping

    with worker_session() as db:
        worker = Worker(db, stopping)
        while not stopping():
            try:
                worked = worker.work_once()
            except Stopping:
                break
            except ConnectionLost:
                logger.error("lost the database connection; another worker takes over")
                raise SystemExit(1)
            except Exception:
                # The send it belongs to has ended as failed; the others go on.
                logger.error("a portion ended with an error; the send is marked failed")
                worked = True
            if not worked:
                time.sleep(IDLE_SECONDS)


def main() -> int:
    _logging()
    count = worker_count()
    parent = os.getppid() if "--stop-with-parent" in sys.argv[1:] else None
    told = []
    signal.signal(signal.SIGTERM, lambda *_: told.append(True))
    signal.signal(signal.SIGINT, lambda *_: told.append(True))

    def stopping() -> bool:
        return bool(told) or (parent is not None and os.getppid() != parent)

    said = False
    while not stopping() and not database_ready():
        if not said:
            logger.info("waiting for the app to prepare the database")
            said = True
        time.sleep(RESTART_SECONDS)

    # Each worker is a fresh process: nothing of the database connection used
    # above is shared with it.
    fresh = multiprocessing.get_context("spawn")
    workers: dict[int, multiprocessing.Process] = {}
    if not stopping():
        logger.info("starting %d send worker(s)", count)
    while not stopping():
        for number in range(1, count + 1):
            process = workers.get(number)
            if process is None or not process.is_alive():
                if process is not None:
                    logger.warning("worker %d ended (%s); starting it again", number, process.exitcode)
                workers[number] = fresh.Process(target=run_worker, args=(os.getpid(),), name=f"worker-{number}")
                workers[number].start()
        time.sleep(RESTART_SECONDS)
    for process in workers.values():
        if process.is_alive():
            process.terminate()
    for process in workers.values():
        process.join()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
