"""Verify SQLite WAL, foreign keys, and concurrent readers/writers.

Uses a temporary synthetic database and removes it on exit. It never opens the
application's real database or inserts production data.
"""

from __future__ import annotations

import tempfile
import sys
import threading
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

# When a script is launched by file path, Python puts `scripts/` at sys.path[0].
# Add the project root so the local `app` package is importable from any cwd.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store


WRITE_COUNT = 30
WRITER_TIMEOUT_SECONDS = 4


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="ogk-task007-") as temp_dir:
        database_path = Path(temp_dir) / "task007-check.db"
        engine, _sessions = create_store(database_path)
        try:
            with engine.connect() as connection:
                journal_mode = connection.exec_driver_sql("PRAGMA journal_mode").scalar_one()
                foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()
                if str(journal_mode).lower() != "wal":
                    raise RuntimeError(f"Expected WAL, got {journal_mode!r}")
                if int(foreign_keys) != 1:
                    raise RuntimeError(f"Expected foreign_keys=1, got {foreign_keys!r}")
                connection.exec_driver_sql(
                    "CREATE TABLE wal_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)"
                )
                connection.exec_driver_sql(
                    "CREATE TABLE fk_parent_probe (id INTEGER PRIMARY KEY)"
                )
                connection.exec_driver_sql(
                    "CREATE TABLE fk_child_probe ("
                    "id INTEGER PRIMARY KEY, parent_id INTEGER NOT NULL "
                    "REFERENCES fk_parent_probe(id))"
                )

            print("WAL mode: PASS (journal_mode=wal)")
            print("Foreign keys: PASS (PRAGMA foreign_keys=1)")

            try:
                with engine.begin() as connection:
                    connection.execute(
                        text("INSERT INTO fk_child_probe (id, parent_id) VALUES (1, 999)")
                    )
            except IntegrityError:
                print("Foreign-key enforcement: PASS (orphan row rejected)")
            else:
                raise RuntimeError("Foreign-key enforcement failed: orphan row was accepted")

            reader_snapshot_open = threading.Event()
            writer_finished = threading.Event()
            writer_errors: list[BaseException] = []

            def writer() -> None:
                try:
                    if not reader_snapshot_open.wait(timeout=WRITER_TIMEOUT_SECONDS):
                        raise TimeoutError("Reader did not open its snapshot")
                    for index in range(WRITE_COUNT):
                        with engine.begin() as connection:
                            connection.execute(
                                text("INSERT INTO wal_probe (value) VALUES (:value)"),
                                {"value": f"synthetic-{index}"},
                            )
                except BaseException as exc:  # captured to report in the main thread
                    writer_errors.append(exc)
                finally:
                    writer_finished.set()

            worker = threading.Thread(target=writer, name="task007-writer", daemon=True)
            worker.start()

            with engine.connect() as reader:
                reader.exec_driver_sql("BEGIN")
                initial_count = reader.execute(
                    text("SELECT COUNT(*) FROM wal_probe")
                ).scalar_one()
                reader_snapshot_open.set()
                completed_while_snapshot_open = writer_finished.wait(
                    timeout=WRITER_TIMEOUT_SECONDS
                )
                if not completed_while_snapshot_open:
                    reader.rollback()
                    worker.join(timeout=WRITER_TIMEOUT_SECONDS)
                    raise RuntimeError(
                        "Writer could not commit while a reader snapshot remained open"
                    )
                snapshot_count = reader.execute(
                    text("SELECT COUNT(*) FROM wal_probe")
                ).scalar_one()
                reader.rollback()

            worker.join(timeout=1)
            if worker.is_alive():
                raise RuntimeError("Writer thread did not stop")
            if writer_errors:
                raise RuntimeError(f"Writer failed: {writer_errors[0]}")
            if initial_count != 0 or snapshot_count != initial_count:
                raise RuntimeError(
                    "Reader snapshot changed unexpectedly: "
                    f"initial={initial_count}, during={snapshot_count}"
                )

            with engine.connect() as connection:
                final_count = connection.execute(
                    text("SELECT COUNT(*) FROM wal_probe")
                ).scalar_one()
            if final_count != WRITE_COUNT:
                raise RuntimeError(f"Expected {WRITE_COUNT} committed rows, got {final_count}")

            print(
                "Concurrent reader/writer: PASS "
                f"(reader snapshot stayed at {snapshot_count}; "
                f"writer committed {final_count} rows before reader closed)"
            )
            print("Database: temporary synthetic file; removed automatically")
            print("TASK-007 WAL verification: PASS")
            return 0
        finally:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
