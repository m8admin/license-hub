from fastapi import APIRouter, Depends, HTTPException
from app.api.auth import require_auth
from app.database import get_db
from app.models import VendorCreate

router = APIRouter(prefix="/api/vendors", tags=["vendors"], dependencies=[Depends(require_auth)])


@router.get("")
def list_vendors():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM vendors ORDER BY name").fetchall()
    return [dict(r) for r in rows]


@router.post("", status_code=201)
def create_vendor(vendor: VendorCreate):
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO vendors (name, website, currency, notes) VALUES (?, ?, ?, ?)",
            (vendor.name, vendor.website, vendor.currency, vendor.notes),
        )
    return {"id": cur.lastrowid}


@router.put("/{vendor_id}")
def update_vendor(vendor_id: int, vendor: VendorCreate):
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE vendors SET name=?, website=?, currency=?, notes=? WHERE id=?",
            (vendor.name, vendor.website, vendor.currency, vendor.notes, vendor_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Vendor not found")
    return {"ok": True}


@router.delete("/{vendor_id}")
def delete_vendor(vendor_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM vendors WHERE id=?", (vendor_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Vendor not found")
    return {"ok": True}
