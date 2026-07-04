from fastapi import APIRouter, Depends
from app.api.auth import require_auth
from app.jobs.backup import job_backup

router = APIRouter(prefix="/api/backup", tags=["backup"], dependencies=[Depends(require_auth)])


@router.post("/run")
async def run_backup():
    await job_backup()
    return {"ok": True}
