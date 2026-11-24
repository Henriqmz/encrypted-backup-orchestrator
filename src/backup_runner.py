from __future__ import annotations

import hashlib
import shutil
import sqlite3
import tarfile
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class BackupArtifact:
    archive_path: Path
    checksum_path: Path
    sha256: str
    pruned_count: int


def snapshot_sqlite(source_db: Path, target_db: Path) -> None:
    """Performs an online, transactionally consistent SQLite snapshot."""
    target_db.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(source_db)
    dst_conn = sqlite3.connect(target_db)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def prune_old_backups(backup_dir: Path, prefix: str, keep_last: int = 7) -> int:
    archives = sorted(backup_dir.glob(f"{prefix}_*.tar.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
    removed = 0
    for old in archives[keep_last:]:
        old.unlink(missing_ok=True)
        sha_file = old.with_suffix(old.suffix + ".sha256")
        sha_file.unlink(missing_ok=True)
        removed += 1
    return removed


def run_backup(
    sqlite_dbs: list[Path],
    config_files: list[Path],
    backup_dir: Path,
    prefix: str = "backup_server",
    keep_last: int = 7,
    timestamp_tag: str | None = None,
) -> BackupArtifact:
    backup_dir.mkdir(parents=True, exist_ok=True)
    tag = timestamp_tag or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    archive_path = backup_dir / f"{prefix}_{tag}.tar.gz"

    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        db_stage = stage / "databases"
        cfg_stage = stage / "configs"
        db_stage.mkdir()
        cfg_stage.mkdir()

        for db in sqlite_dbs:
            if db.exists():
                snapshot_sqlite(db, db_stage / db.name)

        for cfg in config_files:
            if cfg.exists():
                shutil.copy2(cfg, cfg_stage / cfg.name)

        with tarfile.open(archive_path, "w:gz") as tar:
            tar.add(db_stage, arcname="databases")
            tar.add(cfg_stage, arcname="configs")

    digest = sha256_file(archive_path)
    checksum_path = archive_path.with_suffix(archive_path.suffix + ".sha256")
    checksum_path.write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
    pruned = prune_old_backups(backup_dir, prefix=prefix, keep_last=keep_last)

    return BackupArtifact(
        archive_path=archive_path,
        checksum_path=checksum_path,
        sha256=digest,
        pruned_count=pruned,
    )
