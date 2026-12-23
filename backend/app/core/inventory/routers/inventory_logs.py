"""库存流水 API"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.inventory.services import inventory_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/inventory", tags=["进销存-库存流水"])


@router.get("/inventory-logs")
def list_inventory_logs(
    material_id: int = Query(None, description="按材料筛选"),
    change_type: str = Query(None, description="按变动类型筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """库存流水列表（含批次追溯）"""
    items, total = inventory_service.get_inventory_logs(
        db, material_id=material_id, change_type=change_type,
        page=page, page_size=page_size,
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}
