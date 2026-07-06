from typing import Optional
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.auth import require_auth
from app.database import get_db
from app.installments import compute_installments
from app.models import LicenseAssetCreate, LicenseAssetUpdate

router = APIRouter(prefix="/api/licenses", tags=["licenses"], dependencies=[Depends(require_auth)])

LIST_QUERY = """
    SELECT la.*, pl.name as plan_name, pl.license_type, pl.billing_term,
           pr.name as product_name, pr.category, v.name as vendor_name, prov.name as provider_name,
           (SELECT COUNT(*) FROM assignments a WHERE a.license_asset_id = la.id AND a.unassigned_date IS NULL) as seats_used
    FROM license_assets la
    JOIN plans pl ON pl.id = la.plan_id
    JOIN products pr ON pr.id = pl.product_id
    JOIN vendors v ON v.id = pr.vendor_id
    LEFT JOIN providers prov ON prov.id = la.provider_id
"""


@router.get("")
def list_licenses(status: Optional[str] = None):
    query = LIST_QUERY
    params: tuple = ()
    if status:
        query += " WHERE la.status=?"
        params = (status,)
    query += " ORDER BY la.renewal_date IS NULL, la.renewal_date"
    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


@router.get("/renewals")
def upcoming_renewals(within_days: int = Query(90, ge=1)):
    cutoff = (date.today() + timedelta(days=within_days)).isoformat()
    query = LIST_QUERY + """
        WHERE la.renewal_date IS NOT NULL AND la.renewal_date <= ? AND la.status='active'
        ORDER BY la.renewal_date
    """
    with get_db() as conn:
        rows = conn.execute(query, (cutoff,)).fetchall()
    return [dict(r) for r in rows]


@router.get("/{license_id}")
def get_license(license_id: int):
    with get_db() as conn:
        row = conn.execute(LIST_QUERY + " WHERE la.id=?", (license_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="License not found")
    return dict(row)


@router.get("/{license_id}/installments")
def license_installments(license_id: int):
    with get_db() as conn:
        row = conn.execute(
            "SELECT purchase_date, installment_months, purchased_price, currency FROM license_assets WHERE id=?",
            (license_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="License not found")
    purchase_date = date.fromisoformat(row["purchase_date"]) if row["purchase_date"] else None
    return compute_installments(purchase_date, row["installment_months"], row["purchased_price"], row["currency"])


@router.post("", status_code=201)
def create_license(asset: LicenseAssetCreate):
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO license_assets
               (plan_id, seats_total, purchase_date, renewal_date, auto_renew, purchased_price,
                currency, installment_months, provider_id, source_url, contract_ref, status, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (asset.plan_id, asset.seats_total,
             str(asset.purchase_date) if asset.purchase_date else None,
             str(asset.renewal_date) if asset.renewal_date else None,
             int(asset.auto_renew), asset.purchased_price, asset.currency, asset.installment_months,
             asset.provider_id, asset.source_url, asset.contract_ref, asset.status.value, asset.notes),
        )
    return {"id": cur.lastrowid}


@router.put("/{license_id}")
def update_license(license_id: int, updates: LicenseAssetUpdate):
    fields = updates.model_dump(exclude_unset=True)
    if not fields:
        return {"ok": True}
    set_clause = ", ".join(f"{k}=?" for k in fields)
    values = []
    for k, v in fields.items():
        if k in ("purchase_date", "renewal_date") and v is not None:
            v = str(v)
        elif k == "auto_renew":
            v = int(v)
        elif k == "status":
            v = v.value if hasattr(v, "value") else v
        values.append(v)
    values.append(license_id)
    with get_db() as conn:
        cur = conn.execute(
            f"UPDATE license_assets SET {set_clause}, updated_at=datetime('now') WHERE id=?",
            values,
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="License not found")
    return {"ok": True}


@router.delete("/{license_id}")
def delete_license(license_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM license_assets WHERE id=?", (license_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="License not found")
    return {"ok": True}
