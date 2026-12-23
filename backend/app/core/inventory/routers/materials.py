"""材料管理 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.inventory.schemas import MaterialCreate, MaterialUpdate
from app.core.inventory.services import material_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/inventory", tags=["进销存-材料"])


@router.get("/materials")
def list_materials(
    keyword: str = Query(None, description="搜索关键词（名称/序号/规格）"),
    category: str = Query(None, description="分类筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at", description="排序字段：code/name/created_at"),
    order: str = Query("desc", description="排序方向：asc/desc"),
    db: Session = Depends(get_db),
):
    """材料列表（含实时库存）"""
    items, total = material_service.list_materials(db, keyword, category, page, page_size, sort_by, order)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/materials/{material_id}")
def get_material(material_id: int, db: Session = Depends(get_db)):
    """材料详情（含批次列表）"""
    detail = material_service.get_material_detail(db, material_id)
    if not detail:
        raise HTTPException(404, detail="材料不存在")
    return detail


@router.post("/materials", status_code=201)
def create_material(data: MaterialCreate, db: Session = Depends(get_db)):
    """创建材料"""
    if material_service.check_code_exists(db, data.code):
        raise HTTPException(409, detail="序号已存在")
    material = material_service.create_material(db, data)
    return {"id": material.id, "message": "材料创建成功"}


@router.put("/materials/{material_id}")
def update_material(material_id: int, data: MaterialUpdate, db: Session = Depends(get_db)):
    """更新材料"""
    material = material_service.update_material(db, material_id, data)
    if not material:
        raise HTTPException(404, detail="材料不存在")
    return {"message": "更新成功"}


@router.delete("/materials/{material_id}")
def delete_material(material_id: int, db: Session = Depends(get_db)):
    """删除材料（需无库存）"""
    try:
        success = material_service.delete_material(db, material_id)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    if not success:
        raise HTTPException(404, detail="材料不存在")
    return {"message": "删除成功"}
