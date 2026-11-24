import sqlite3
import tarfile
import time
from pathlib import Path

from src.backup_runner import run_backup, sha256_file


def test_atomic_sqlite_backup_and_retention(tmp_path: Path):
    src_db = tmp_path / "service.db"
    conn = sqlite3.connect(src_db)
    try:
        with conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, label TEXT)")
            conn.execute("INSERT INTO events (label) VALUES ('ok')")
    finally:
        conn.close()

    cfg = tmp_path / "app.ini"
    cfg.write_text("[app]\nmode=demo\n", encoding="utf-8")
    out_dir = tmp_path / "backups"

    a1 = run_backup([src_db], [cfg], out_dir, prefix="srv", keep_last=2, timestamp_tag="20261101_010000")
    time.sleep(0.05)
    a2 = run_backup([src_db], [cfg], out_dir, prefix="srv", keep_last=2, timestamp_tag="20261102_010000")
    time.sleep(0.05)
    a3 = run_backup([src_db], [cfg], out_dir, prefix="srv", keep_last=2, timestamp_tag="20261103_010000")

    assert a3.pruned_count == 1
    assert not a1.archive_path.exists()
    assert a2.archive_path.exists() and a3.archive_path.exists()
    assert sha256_file(a3.archive_path) == a3.sha256

    with tarfile.open(a3.archive_path, "r:gz") as tar:
        names = tar.getnames()
    assert "databases/service.db" in names
    assert "configs/app.ini" in names
