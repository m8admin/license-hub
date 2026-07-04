from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from app.api.auth import require_auth
from app.database import get_db
from app.models import PlanCreate

router = APIRouter(prefix="/api/plans", tags=["plans"], dependencies=[Depends(require_auth)])

LIST_QUERY = """
    SELECT pl.*, pr.name as product_name, pr.vendor_id, v.name as vendor_name, v.currency as vendor_currency
    FROM plans pl
    JOIN products pr ON pr.id = pl.product_id
    JOIN vendors v ON v.id = pr.vendor_id
"""


def _to_dict(row):
    d = dict(row)
    d["currency"] = d.pop("vendor_currency")
    return d


@router.get("")
def list_plans(product_id: Optional[int] = None):
    query = LIST_QUERY
    params: tuple = ()
    if product_id:
        query += " WHERE pl.product_id=?"
        params = (product_id,)
    query += " ORDER BY v.name, pr.name, pl.name"
    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_to_dict(r) for r in rows]


@router.get("/{plan_id}")
def get_plan(plan_id: int):
    with get_db() as conn:
        row = conn.execute(LIST_QUERY + " WHERE pl.id=?", (plan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Plan not found")
    return _to_dict(row)


@router.post("", status_code=201)
def create_plan(plan: PlanCreate):
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO plans (product_id, name, license_type, billing_term, seat_unit, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (plan.product_id, plan.name, plan.license_type.value, plan.billing_term.value,
             plan.seat_unit.value, plan.notes),
        )
    return {"id": cur.lastrowid}


@router.put("/{plan_id}")
def update_plan(plan_id: int, plan: PlanCreate):
    with get_db() as conn:
        cur = conn.execute(
            """UPDATE plans SET product_id=?, name=?, license_type=?, billing_term=?, seat_unit=?, notes=?
               WHERE id=?""",
            (plan.product_id, plan.name, plan.license_type.value, plan.billing_term.value,
             plan.seat_unit.value, plan.notes, plan_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Plan not found")
    return {"ok": True}


@router.delete("/{plan_id}")
def delete_plan(plan_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM plans WHERE id=?", (plan_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Plan not found")
    return {"ok": True}
