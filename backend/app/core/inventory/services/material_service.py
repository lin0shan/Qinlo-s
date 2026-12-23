"""材料管理业务逻辑

提供材料 CRUD、库存查询、搜索筛选、库存预警等功能。
库存计算 = SUM(InventoryBatch.qty)，实时计算无冗余字段。
"""


from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.inventory.models.material import InventoryBatch, Material
from app.core.inventory.schemas import MaterialCreate, MaterialUpdate
from app.core.inventory.services import code_service
from app.logging import get_logger

logger = get_logger("operations")


# 允许服务端排序的字段白名单，避免拼接用户输入
_SORT_COLUMNS = {
    "code": Material.code,
    "name": Material.name,
    "created_at": Material.created_at,
}


def list_materials(
    db: Session,
    keyword: str | None = None,
    category: str | None = None,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "created_at",
    order: str = "desc",
) -> tuple[list[dict], int]:
    """材料列表（含实时库存），支持关键词搜索、分类筛选与服务端排序"""
    q = db.query(Material)
    if keyword:
        q = q.filter(
            Material.name.ilike(f"%{keyword}%")
            | Material.code.ilike(f"%{keyword}%")
            | Material.spec.ilike(f"%{keyword}%")
        )
    if category:
        q = q.filter(Material.category == category)

    total = q.count()
    column = _SORT_COLUMNS.get(sort_by, Material.created_at)
    order_by = column.asc() if order == "asc" else column.desc()
    items = q.order_by(order_by, Material.id.desc()).offset((page - 1) * page_size).limit(page_size).all()

    # 批量查询库存
    material_ids = [m.id for m in items]
    stock_map = get_stock_map(db, material_ids)

    result = []
    for m in items:
        stock = stock_map.get(m.id, 0)
        result.append({
            "id": m.id,
            "code": m.code,
            "name": m.name,
            "spec": m.spec,
            "industry_attr1": m.industry_attr1,
            "industry_attr2": m.industry_attr2,
            "category": m.category,
            "unit": m.unit,
            "sale_price": m.sale_price,
            "safety_stock": m.safety_stock,
            "remark": m.remark,
            "stock_qty": stock,
            "stock_status": _get_stock_status(stock, m.safety_stock),
            "created_at": m.created_at.isoformat() if m.created_at else None,
            "updated_at": m.updated_at.isoformat() if m.updated_at else None,
        })
    return result, total


def get_material(db: Session, material_id: int) -> Material | None:
    return db.query(Material).filter(Material.id == material_id).first()


def get_material_detail(db: Session, material_id: int) -> dict | None:
    """获取材料详情（含实时库存和批次列表）"""
    m = get_material(db, material_id)
    if not m:
        return None

    stock = get_stock(db, material_id)
    batches = (
        db.query(InventoryBatch)
        .filter(InventoryBatch.material_id == material_id, InventoryBatch.qty > 0)
        .order_by(InventoryBatch.created_at)
        .all()
    )

    return {
        "id": m.id,
        "code": m.code,
        "name": m.name,
        "spec": m.spec,
        "industry_attr1": m.industry_attr1,
        "industry_attr2": m.industry_attr2,
        "category": m.category,
        "unit": m.unit,
        "sale_price": m.sale_price,
        "safety_stock": m.safety_stock,
        "remark": m.remark,
        "stock_qty": stock,
        "stock_status": _get_stock_status(stock, m.safety_stock),
        "batches": [
            {
                "id": b.id,
                "lot_no": b.lot_no,
                "qty": b.qty,
                "cost_price": b.cost_price,
                "manufacturer": b.manufacturer,
                "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in batches
        ],
        "created_at": m.created_at.isoformat() if m.created_at else None,
        "updated_at": m.updated_at.isoformat() if m.updated_at else None,
    }


def create_material(db: Session, data: MaterialCreate) -> Material:
    """创建材料（code 留空时按 prefix 自动生成）"""
    from app.core.inventory.services.code_service import generate_material_code

    # 自动编码路径需在锁内完成生成到落库，避免并发下流水号重复
    with code_service.code_transaction_lock():
        if data.code:
            code = data.code
        else:
            if not data.prefix:
                raise ValueError("物料编码留空时 prefix 必填")
            code = generate_material_code(db, data.prefix)

        material = Material(
            code=code,
            barcode=data.barcode or "",
            name=data.name,
            spec=data.spec,
            industry_attr1=data.industry_attr1,
            industry_attr2=data.industry_attr2,
            category=data.category,
            unit=data.unit,
            sale_price=data.sale_price,
            safety_stock=data.safety_stock,
            remark=data.remark,
        )
        db.add(material)
        db.commit()
    db.refresh(material)
    logger.info("material_created", material_id=material.id, code=material.code)
    return material


def update_material(db: Session, material_id: int, data: MaterialUpdate) -> Material | None:
    """更新材料"""
    m = get_material(db, material_id)
    if not m:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(m, key, value)

    db.commit()
    db.refresh(m)
    logger.info("material_updated", material_id=material_id)
    return m


def delete_material(db: Session, material_id: int) -> bool:
    """删除材料（需无库存）"""
    stock = get_stock(db, material_id)
    if stock > 0:
        raise ValueError(f"材料有库存 {stock}，无法删除")

    m = get_material(db, material_id)
    if not m:
        return False

    db.delete(m)
    db.commit()
    logger.info("material_deleted", material_id=material_id)
    return True


def check_code_exists(db: Session, code: str, exclude_id: int = 0) -> bool:
    """检查序号是否已存在"""
    q = db.query(Material).filter(Material.code == code)
    if exclude_id:
        q = q.filter(Material.id != exclude_id)
    return q.first() is not None


def get_stock(db: Session, material_id: int) -> int:
    """获取材料实时库存（SUM InventoryBatch.qty）"""
    result = (
        db.query(func.sum(InventoryBatch.qty))
        .filter(InventoryBatch.material_id == material_id)
        .scalar()
    )
    return result or 0


def get_stock_map(db: Session, material_ids: list[int]) -> dict[int, int]:
    """批量获取材料库存"""
    if not material_ids:
        return {}
    rows = (
        db.query(InventoryBatch.material_id, func.sum(InventoryBatch.qty))
        .filter(InventoryBatch.material_id.in_(material_ids))
        .group_by(InventoryBatch.material_id)
        .all()
    )
    return {row[0]: (row[1] or 0) for row in rows}


def _get_stock_status(stock: int, safety_stock: int) -> str:
    """库存状态：shortage(缺货) / warning(预警) / normal(正常)"""
    if stock <= 0:
        return "shortage"
    if stock <= safety_stock:
        return "warning"
    return "normal"
