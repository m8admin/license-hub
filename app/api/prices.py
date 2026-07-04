from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from app.api.auth import require_auth
from app.database import get_db
from app.models import PriceObservationCreate

router = APIRouter(prefix="/api", tags=["prices"], dependencies=[Depends(require_auth)])

REVERIFY_DAYS = 90


@router.get("/plans/{plan_id}/price-history")
def price_history(plan_id: int):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT po.*, prov.name as provider_name
               FROM price_observations po
               LEFT JOIN providers prov ON prov.id = po.provider_id
               WHERE po.plan_id=? ORDER BY po.observed_date""",
            (plan_id,),
        ).fetchall()
    observations = [dict(r) for r in rows]

    cutoff = (date.today() - timedelta(days=REVERIFY_DAYS)).isoformat()
    latest_market = None
    for obs in observations:
        if obs["price_type"] in ("list", "store_page"):
            if latest_market is None or obs["observed_date"] > latest_market["observed_date"]:
                latest_market = obs
    needs_reverify = bool(latest_market) and latest_market["observed_date"] < cutoff

    return {
        "observations": observations,
        "needs_reverify": needs_reverify,
        "latest_market_observation": latest_market,
    }


@router.post("/prices", status_code=201)
def create_price_observation(obs: PriceObservationCreate):
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO price_observations
               (plan_id, price, currency, price_type, provider_id, source_url, observed_date, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (obs.plan_id, obs.price, obs.currency, obs.price_type.value, obs.provider_id,
             obs.source_url, str(obs.observed_date), obs.notes),
        )
    return {"id": cur.lastrowid}


@router.delete("/prices/{observation_id}")
def delete_price_observation(observation_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM price_observations WHERE id=?", (observation_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Price observation not found")
    return {"ok": True}
