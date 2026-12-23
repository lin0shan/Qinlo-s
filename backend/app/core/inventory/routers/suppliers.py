"""供应商管理 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.inventory.models.supplier import Supplier
from app.core.inventory.schemas import SupplierCreate, SupplierUpdate
from app.database import get_db
from app.logging import get_logger

logger = get_logger("operations")

router = APIRouter(prefix="/api/v1/inventory", tags=["进销存-供应商"])


@router.get("/suppliers")
def list_suppliers(
    keyword: str = Query(None, description="搜索关键词（名称/联系人/电话）"),
    db: Session = Depends(get_db),
):
    """供应商列表"""
    q = db.query(Supplier)
    if keyword:
        q = q.filter(
            Supplier.name.ilike(f"%{keyword}%")
            | Supplier.contact.ilike(f"%{keyword}%")
            | Supplier.phone.ilike(f"%{keyword}%")
        )
    items = q.order_by(Supplier.name).all()
    return [
        {"id": s.id, "name": s.name, "contact": s.contact, "phone": s.phone, "tax_no": s.tax_no, "remark": s.remark}
        for s in items
    ]


@router.post("/suppliers", status_code=201)
def create_supplier(data: SupplierCreate, db: Session = Depends(get_db)):
    """创建供应商"""
    supplier = Supplier(**data.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    logger.info("supplier_created", supplier_id=supplier.id)
    return {"id": supplier.id, "message": "供应商创建成功"}


@router.put("/suppliers/{supplier_id}")
def update_supplier(supplier_id: int, data: SupplierUpdate, db: Session = Depends(get_db)):
    """更新供应商"""
    s = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not s:
        raise HTTPException(404, detail="供应商不存在")

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(s, key, value)

    db.commit()
    logger.info("supplier_updated", supplier_id=supplier_id)
    return {"message": "更新成功"}


@router.delete("/suppliers/{supplier_id}")
def delete_supplier(supplier_id: int, db: Session = Depends(get_db)):
    """删除供应商"""
    s = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not s:
        raise HTTPException(404, detail="供应商不存在")

    db.delete(s)
    db.commit()
    logger.info("supplier_deleted", supplier_id=supplier_id)
    return {"message": "删除成功"}
