from datetime import date, timedelta
from fastapi import APIRouter, Depends, Query
from app.api.auth import require_auth
from app.database import get_db

router = APIRouter(prefix="/api/analytics", tags=["analytics"], dependencies=[Depends(require_auth)])


@router.get("/spend")
def spend_summary(group_by: str = Query("vendor", pattern="^(vendor|category|provider)$")):
    group_col = {
        "vendor": "v.name",
        "category": "COALESCE(pr.category, 'Uncategorized')",
        "provider": "COALESCE(prov.name, 'Direct')",
    }[group_by]
    query = f"""
        SELECT {group_col} as label, SUM(COALESCE(la.purchased_price, 0)) as total
        FROM license_assets la
        JOIN plans pl ON pl.id = la.plan_id
        JOIN products pr ON pr.id = pl.product_id
        JOIN vendors v ON v.id = pr.vendor_id
        LEFT JOIN providers prov ON prov.id = la.provider_id
        WHERE la.status='active'
        GROUP BY {group_col}
        ORDER BY total DESC
    """
    with get_db() as conn:
        rows = conn.execute(query).fetchall()
    return [dict(r) for r in rows]


@router.get("/utilization")
def utilization():
    query = """
        SELECT la.id as license_id, pl.name as plan_name, pr.name as product_name, v.name as vendor_name,
               la.seats_total,
               (SELECT COUNT(*) FROM assignments a WHERE a.license_asset_id = la.id AND a.unassigned_date IS NULL) as seats_used
        FROM license_assets la
        JOIN plans pl ON pl.id = la.plan_id
        JOIN products pr ON pr.id = pl.product_id
        JOIN vendors v ON v.id = pr.vendor_id
        WHERE la.status='active'
        ORDER BY v.name, pr.name
    """
    with get_db() as conn:
        rows = conn.execute(query).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["utilization_pct"] = round(d["seats_used"] / d["seats_total"] * 100, 1) if d["seats_total"] else 0
        result.append(d)
    return result


@router.get("/price-deltas")
def price_deltas():
    query = """
        SELECT pl.id as plan_id, pl.name as plan_name, pr.name as product_name, v.name as vendor_name,
               la.purchased_price, la.currency
        FROM license_assets la
        JOIN plans pl ON pl.id = la.plan_id
        JOIN products pr ON pr.id = pl.product_id
        JOIN vendors v ON v.id = pr.vendor_id
        WHERE la.status='active' AND la.purchased_price IS NOT NULL
    """
    with get_db() as conn:
        assets = conn.execute(query).fetchall()
        result = []
        for a in assets:
            latest = conn.execute(
                """SELECT po.price, po.observed_date, prov.name as provider_name
                   FROM price_observations po
                   LEFT JOIN providers prov ON prov.id = po.provider_id
                   WHERE po.plan_id=? AND po.price_type IN ('list','store_page')
                   ORDER BY po.observed_date DESC LIMIT 1""",
                (a["plan_id"],),
            ).fetchone()
            if not latest:
                continue
            delta = latest["price"] - a["purchased_price"]
            result.append({
                "plan_id": a["plan_id"],
                "plan_name": a["plan_name"],
                "product_name": a["product_name"],
                "vendor_name": a["vendor_name"],
                "currency": a["currency"],
                "purchased_price": a["purchased_price"],
                "current_market_price": latest["price"],
                "current_price_date": latest["observed_date"],
                "provider_name": latest["provider_name"] or "Direct",
                "delta": round(delta, 2),
                "delta_pct": round(delta / a["purchased_price"] * 100, 1) if a["purchased_price"] else 0,
            })
    return result


@router.get("/renewals-summary")
def renewals_summary():
    windows = [30, 60, 90]
    query = """SELECT COUNT(*) as cnt FROM license_assets
               WHERE status='active' AND renewal_date IS NOT NULL AND renewal_date <= ?"""
    with get_db() as conn:
        return {
            f"within_{w}_days": conn.execute(
                query, ((date.today() + timedelta(days=w)).isoformat(),)
            ).fetchone()["cnt"]
            for w in windows
        }
