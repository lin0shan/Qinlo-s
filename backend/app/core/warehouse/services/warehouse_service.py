"""仓库与库位基础数据服务。"""
from sqlalchemy.orm import Session

from app.core.inventory.models.warehouse import Location, Warehouse
from app.core.warehouse.schemas import LocationCreate, LocationUpdate, WarehouseCreate, WarehouseUpdate
from app.logging import get_logger

logger = get_logger("operations")


def list_warehouses(db: Session) -> list[dict]:
    """仓库列表"""
    return [
        {
            "id": w.id,
            "code": w.code,
            "name": w.name,
            "address": w.address,
        }
        for w in db.query(Warehouse).order_by(Warehouse.code).all()
    ]


def create_warehouse(db: Session, data: WarehouseCreate) -> Warehouse:
    """新建仓库"""
    if db.query(Warehouse).filter(Warehouse.code == data.code).first():
        raise ValueError("仓库编码已存在")
    warehouse = Warehouse(**data.model_dump())
    db.add(warehouse)
    db.commit()
    db.refresh(warehouse)
    return warehouse


def update_warehouse(db: Session, warehouse_id: int, data: WarehouseUpdate) -> Warehouse | None:
    """编辑仓库"""
    warehouse = db.query(Warehouse).filter(Warehouse.id == warehouse_id).first()
    if not warehouse:
        return None
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(warehouse, key, value)
    db.commit()
    db.refresh(warehouse)
    return warehouse


def delete_warehouse(db: Session, warehouse_id: int) -> bool:
    """删除仓库（存在库位时拒绝）"""
    warehouse = db.query(Warehouse).filter(Warehouse.id == warehouse_id).first()
    if not warehouse:
        return False
    if db.query(Location).filter(Location.warehouse_id == warehouse_id).count():
        raise ValueError("仓库下存在库位，无法删除")
    db.delete(warehouse)
    db.commit()
    return True


def list_locations(db: Session, warehouse_id: int | None = None) -> list[dict]:
    """库位列表"""
    q = db.query(Location)
    if warehouse_id:
        q = q.filter(Location.warehouse_id == warehouse_id)
    return [
        {
            "id": loc.id,
            "warehouse_id": loc.warehouse_id,
            "code": loc.code,
            "capacity": loc.capacity,
        }
        for loc in q.order_by(Location.code).all()
    ]


def create_location(db: Session, data: LocationCreate) -> Location:
    """新建库位"""
    if not db.query(Warehouse).filter(Warehouse.id == data.warehouse_id).first():
        raise ValueError("仓库不存在")
    if db.query(Location).filter(Location.code == data.code).first():
        raise ValueError("库位编码已存在")
    location = Location(**data.model_dump())
    db.add(location)
    db.commit()
    db.refresh(location)
    return location


def update_location(db: Session, location_id: int, data: LocationUpdate) -> Location | None:
    """编辑库位"""
    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        return None
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(location, key, value)
    db.commit()
    db.refresh(location)
    return location


def delete_location(db: Session, location_id: int) -> bool:
    """删除库位（存在库存时拒绝）"""
    from app.core.inventory.models.material import InventoryBatch

    location = db.query(Location).filter(Location.id == location_id).first()
    if not location:
        return False
    if db.query(InventoryBatch).filter(InventoryBatch.location_id == location_id).count():
        raise ValueError("库位下存在库存，无法删除")
    db.delete(location)
    db.commit()
    return True


def get_location_by_code(db: Session, code: str) -> Location | None:
    """按编码查询库位"""
    return db.query(Location).filter(Location.code == code).first()
