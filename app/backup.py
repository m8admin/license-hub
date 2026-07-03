import os
import sqlite3
from datetime import datetime
from app.config import DB_PATH, BACKUP_DIR, MAX_LOCAL_BACKUPS


def create_backup() -> str:
    os.makedirs(BACKUP_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUP_DIR, f"license_hub_{timestamp}.db")

    source = sqlite3.connect(DB_PATH)
    dest = sqlite3.connect(backup_path)
    with dest:
        source.backup(dest)
    dest.close()
    source.close()

    _rotate_local_backups()
    return backup_path


def _rotate_local_backups():
    backups = sorted(
        (f for f in os.listdir(BACKUP_DIR) if f.endswith(".db")),
        reverse=True,
    )
    for old in backups[MAX_LOCAL_BACKUPS:]:
        os.remove(os.path.join(BACKUP_DIR, old))
