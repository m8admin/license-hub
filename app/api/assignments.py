from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from app.api.auth import require_auth
from app.database import get_db
from app.models import AssignmentCreate

router = APIRouter(prefix="/api", tags=["assignments"], dependencies=[Depends(require_auth)])


@router.get("/licenses/{license_id}/assignments")
def list_assignments(license_id: int, active_only: bool = False):
    query = "SELECT * FROM assignments WHERE license_asset_id=?"
    if active_only:
        query += " AND unassigned_date IS NULL"
    query += " ORDER BY assigned_date DESC"
    with get_db() as conn:
        rows = conn.execute(query, (license_id,)).fetchall()
    return [dict(r) for r in rows]


@router.post("/assignments", status_code=201)
def create_assignment(assignment: AssignmentCreate):
    with get_db() as conn:
        asset = conn.execute(
            """SELECT seats_total,
                (SELECT COUNT(*) FROM assignments WHERE license_asset_id=? AND unassigned_date IS NULL) as used
               FROM license_assets WHERE id=?""",
            (assignment.license_asset_id, assignment.license_asset_id),
        ).fetchone()
        if not asset:
            raise HTTPException(status_code=404, detail="License not found")
        if asset["used"] >= asset["seats_total"]:
            raise HTTPException(status_code=409, detail="No available seats on this license")
        cur = conn.execute(
            """INSERT INTO assignments
               (license_asset_id, assigned_to_type, user_name, user_email, desktop_name, department, assigned_date, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (assignment.license_asset_id, assignment.assigned_to_type.value, assignment.user_name,
             assignment.user_email, assignment.desktop_name, assignment.department,
             str(assignment.assigned_date), assignment.notes),
        )
    return {"id": cur.lastrowid}


@router.post("/assignments/{assignment_id}/unassign")
def unassign(assignment_id: int):
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE assignments SET unassigned_date=? WHERE id=? AND unassigned_date IS NULL",
            (date.today().isoformat(), assignment_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Active assignment not found")
    return {"ok": True}
