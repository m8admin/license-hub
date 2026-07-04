from fastapi import APIRouter, Depends, HTTPException
from app.api.auth import require_auth
from app.database import get_db
from app.models import ProviderCreate

router = APIRouter(prefix="/api/providers", tags=["providers"], dependencies=[Depends(require_auth)])


@router.get("")
def list_providers():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM providers ORDER BY name").fetchall()
    return [dict(r) for r in rows]


@router.post("", status_code=201)
def create_provider(provider: ProviderCreate):
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO providers (name, website, region, notes) VALUES (?, ?, ?, ?)",
            (provider.name, provider.website, provider.region, provider.notes),
        )
    return {"id": cur.lastrowid}


@router.put("/{provider_id}")
def update_provider(provider_id: int, provider: ProviderCreate):
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE providers SET name=?, website=?, region=?, notes=? WHERE id=?",
            (provider.name, provider.website, provider.region, provider.notes, provider_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Provider not found")
    return {"ok": True}


@router.delete("/{provider_id}")
def delete_provider(provider_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM providers WHERE id=?", (provider_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Provider not found")
    return {"ok": True}
