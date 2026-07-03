from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from app.api.auth import require_auth
from app.database import get_db
from app.models import ProductCreate

router = APIRouter(prefix="/api/products", tags=["products"], dependencies=[Depends(require_auth)])


@router.get("")
def list_products(vendor_id: Optional[int] = None):
    query = "SELECT p.*, v.name as vendor_name FROM products p JOIN vendors v ON v.id=p.vendor_id"
    params: tuple = ()
    if vendor_id:
        query += " WHERE p.vendor_id=?"
        params = (vendor_id,)
    query += " ORDER BY v.name, p.name"
    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


@router.post("", status_code=201)
def create_product(product: ProductCreate):
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO products (vendor_id, name, category, notes) VALUES (?, ?, ?, ?)",
            (product.vendor_id, product.name, product.category, product.notes),
        )
    return {"id": cur.lastrowid}


@router.put("/{product_id}")
def update_product(product_id: int, product: ProductCreate):
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE products SET vendor_id=?, name=?, category=?, notes=? WHERE id=?",
            (product.vendor_id, product.name, product.category, product.notes, product_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Product not found")
    return {"ok": True}


@router.delete("/{product_id}")
def delete_product(product_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM products WHERE id=?", (product_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Product not found")
    return {"ok": True}
