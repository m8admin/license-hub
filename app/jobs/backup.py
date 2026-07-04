import json
import logging
import os
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from app.backup import create_backup
from app.config import GDRIVE_FOLDER_ID, GOOGLE_CREDENTIALS_JSON

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
KEEP_GDRIVE_BACKUPS = 30


async def job_backup():
    logger.info("Running backup")
    try:
        path = create_backup()
        logger.info(f"Local backup created: {path}")
    except Exception as e:
        logger.error(f"Local backup failed: {e}")
        return

    if not GDRIVE_FOLDER_ID or not GOOGLE_CREDENTIALS_JSON:
        logger.info("GDrive upload skipped: not configured")
        return

    try:
        _upload_to_gdrive(path)
        logger.info(f"GDrive backup uploaded: {os.path.basename(path)}")
    except Exception as e:
        logger.error(f"GDrive backup failed: {e}")


def _upload_to_gdrive(file_path: str):
    creds_data = json.loads(GOOGLE_CREDENTIALS_JSON)
    creds = Credentials.from_service_account_info(creds_data, scopes=SCOPES)
    service = build("drive", "v3", credentials=creds, cache_discovery=False)

    filename = os.path.basename(file_path)
    media = MediaFileUpload(file_path, mimetype="application/octet-stream")
    service.files().create(
        body={"name": filename, "parents": [GDRIVE_FOLDER_ID]},
        media_body=media,
        fields="id",
        supportsAllDrives=True,
    ).execute()

    _cleanup_old_gdrive_backups(service)


def _cleanup_old_gdrive_backups(service, keep: int = KEEP_GDRIVE_BACKUPS):
    results = service.files().list(
        q=f"'{GDRIVE_FOLDER_ID}' in parents and trashed=false",
        fields="files(id,name,createdTime)",
        orderBy="createdTime desc",
        pageSize=200,
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()

    files = results.get("files", [])
    for old_file in files[keep:]:
        service.files().delete(fileId=old_file["id"], supportsAllDrives=True).execute()
        logger.info(f"Deleted old GDrive backup: {old_file['name']}")
