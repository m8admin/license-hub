import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

PIN_HASH = os.environ["PIN_HASH"]
JWT_SECRET = os.environ["JWT_SECRET"]
DASHBOARD_AUTH_HOURS = 8

DATA_DIR = os.environ.get("DATA_DIR", str(BASE_DIR / "data"))
DB_PATH = os.path.join(DATA_DIR, "license_hub.db")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
MAX_LOCAL_BACKUPS = 10

TIMEZONE = os.environ.get("TIMEZONE", "Asia/Jerusalem")
GDRIVE_FOLDER_ID = os.environ.get("GDRIVE_FOLDER_ID", "")
GOOGLE_CREDENTIALS_JSON = os.environ.get("GOOGLE_CREDENTIALS_JSON", "")
