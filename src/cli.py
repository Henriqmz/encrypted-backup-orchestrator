from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from .backup_runner import run_backup


def main() -> None:
    parser = argparse.ArgumentParser(description="Atomic SQLite Backup Orchestrator")
    parser.add_argument("--demo", action="store_true", help="Cria banco/config fictícios e executa backup atômico")
    args = parser.parse_args()
    if not args.demo:
        print("Use --demo para rodar a demonstração local.")
        return

    ws = Path("demo_workspace")
    ws.mkdir(exist_ok=True)
    db = ws / "app_demo.db"
    conn = sqlite3.connect(db)
    try:
        with conn:
            conn.execute("CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, name TEXT)")
            conn.execute("INSERT INTO items (name) VALUES ('Registro sintético demo')")
    finally:
        conn.close()

    cfg = ws / "settings.json"
    cfg.write_text('{"env": "demo", "retention_days": 7}\n', encoding="utf-8")

    artifact = run_backup([db], [cfg], backup_dir=Path("backups"), keep_last=5)
    print(f"Backup criado: {artifact.archive_path}")
    print(f"SHA-256:       {artifact.sha256}")
    print(f"Antigos removidos pela retenção: {artifact.pruned_count}")


if __name__ == "__main__":
    main()
