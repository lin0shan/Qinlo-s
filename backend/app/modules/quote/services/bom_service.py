"""BOM模板业务逻辑

提供 BOM 物料清单模板的 CRUD 操作。
"""


from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.logging import get_logger
from app.modules.quote.models.bom_template import BomTemplate
from app.modules.quote.schemas import BomTemplateCreate, BomTemplateUpdate

logger = get_logger("operations")


def create_bom_template(db: Session, data: BomTemplateCreate) -> BomTemplate:
    """创建BOM模板"""
    items = [item.model_dump() for item in data.items]
    template = BomTemplate(
        code=data.code,
        name=data.name,
        items=items,
        industry=data.industry,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    logger.info("bom_template_created", template_id=template.id, code=data.code)
    return template


def get_bom_template(db: Session, template_id: int) -> BomTemplate | None:
    return db.query(BomTemplate).filter(BomTemplate.id == template_id).first()


def list_bom_templates(
    db: Session,
    industry: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """BOM模板列表"""
    q = db.query(BomTemplate)
    if industry:
        q = q.filter(BomTemplate.industry == industry)

    total = q.count()
    items = (
        q.order_by(desc(BomTemplate.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    result = []
    for bt in items:
        result.append({
            "id": bt.id,
            "code": bt.code,
            "name": bt.name,
            "items": bt.items or [],
            "item_count": len(bt.items) if bt.items else 0,
            "industry": bt.industry,
            "created_at": bt.created_at.isoformat() if bt.created_at else None,
        })
    return result, total


def update_bom_template(db: Session, template_id: int, data: BomTemplateUpdate) -> BomTemplate | None:
    """更新BOM模板"""
    bt = get_bom_template(db, template_id)
    if not bt:
        return None

    update_data = data.model_dump(exclude_unset=True)
    if "items" in update_data:
        update_data["items"] = [item if isinstance(item, dict) else item.model_dump() for item in update_data["items"]]

    for key, value in update_data.items():
        setattr(bt, key, value)

    db.commit()
    db.refresh(bt)
    logger.info("bom_template_updated", template_id=template_id)
    return bt


def delete_bom_template(db: Session, template_id: int) -> bool:
    """删除BOM模板"""
    bt = get_bom_template(db, template_id)
    if not bt:
        return False
    db.delete(bt)
    db.commit()
    logger.info("bom_template_deleted", template_id=template_id)
    return True
