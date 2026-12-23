"""仓库与库位 API。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.warehouse import schemas
from app.core.warehouse.services import warehouse_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/warehouse", tags=["仓储-基础数据"])


@router.get("/warehouses")
def list_warehouses(db: Session = Depends(get_db)):
    """仓库列表"""
    return {"items": warehouse_service.list_warehouses(db)}


@router.post("/warehouses", status_code=201)
def create_warehouse(data: schemas.WarehouseCreate, db: Session = Depends(get_db)):
    """新建仓库"""
    try:
        warehouse = warehouse_service.create_warehouse(db, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"id": warehouse.id, "code": warehouse.code}


@router.put("/warehouses/{warehouse_id}")
def update_warehouse(warehouse_id: int, data: schemas.WarehouseUpdate, db: Session = Depends(get_db)):
    """编辑仓库"""
    warehouse = warehouse_service.update_warehouse(db, warehouse_id, data)
    if not warehouse:
        raise HTTPException(404, detail="仓库不存在")
    return {"message": "更新成功"}


@router.delete("/warehouses/{warehouse_id}")
def delete_warehouse(warehouse_id: int, db: Session = Depends(get_db)):
    """删除仓库"""
    try:
        success = warehouse_service.delete_warehouse(db, warehouse_id)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    if not success:
        raise HTTPException(404, detail="仓库不存在")
    return {"message": "删除成功"}


@router.get("/locations")
def list_locations(warehouse_id: int | None = None, db: Session = Depends(get_db)):
    """库位列表"""
    return {"items": warehouse_service.list_locations(db, warehouse_id)}


@router.post("/locations", status_code=201)
def create_location(data: schemas.LocationCreate, db: Session = Depends(get_db)):
    """新建库位"""
    try:
        location = warehouse_service.create_location(db, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"id": location.id, "code": location.code}


@router.put("/locations/{location_id}")
def update_location(location_id: int, data: schemas.LocationUpdate, db: Session = Depends(get_db)):
    """编辑库位"""
    location = warehouse_service.update_location(db, location_id, data)
    if not location:
        raise HTTPException(404, detail="库位不存在")
    return {"message": "更新成功"}


@router.delete("/locations/{location_id}")
def delete_location(location_id: int, db: Session = Depends(get_db)):
    """删除库位"""
    try:
        success = warehouse_service.delete_location(db, location_id)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    if not success:
        raise HTTPException(404, detail="库位不存在")
    return {"message": "删除成功"}
