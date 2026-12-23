"""报价单业务逻辑

提供报价单 CRUD、状态流转、编号自动生成。
状态流转规则：草稿→已发送→已确认/已拒绝→已转化
"""

from datetime import date

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.logging import get_logger
from app.modules.quote.models.quote import Quote
from app.modules.quote.schemas import QuoteCreate, QuoteStatusUpdate, QuoteUpdate

logger = get_logger("operations")

VALID_STATUS_TRANSITIONS = {
    "草稿": ["已发送"],
    "已发送": ["已确认", "已拒绝"],
    "已确认": ["已转化"],
}


def _generate_code(db: Session) -> str:
    """生成报价编号：QO+YYYYMMDD+3位序号"""
    today_str = date.today().strftime("%Y%m%d")
    prefix = f"QO{today_str}"
    latest = (
        db.query(Quote)
        .filter(Quote.code.like(f"{prefix}%"))
        .order_by(desc(Quote.code))
        .first()
    )
    seq = int(latest.code[10:]) + 1 if latest and latest.code else 1
    return f"{prefix}{seq:03d}"


def create_quote(db: Session, data: QuoteCreate) -> Quote:
    """创建报价单"""
    code = _generate_code(db)
    items = [item.model_dump() for item in data.items]
    for item in items:
        item["amount"] = item.get("amount", item["qty"] * item["unit_price"])

    quote = Quote(
        code=code,
        customer=data.customer,
        requirement=data.requirement,
        items=items,
        total_amount=data.total_amount or sum(i["amount"] for i in items),
        bom_template_id=data.bom_template_id,
        status="草稿",
    )
    db.add(quote)
    db.commit()
    db.refresh(quote)
    logger.info("quote_created", quote_id=quote.id, code=code)
    return quote


def get_quote(db: Session, quote_id: int) -> Quote | None:
    return db.query(Quote).filter(Quote.id == quote_id).first()


def list_quotes(
    db: Session,
    status: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """报价单分页列表"""
    q = db.query(Quote)
    if status:
        q = q.filter(Quote.status == status)
    if keyword:
        q = q.filter(
            Quote.code.ilike(f"%{keyword}%")
            | Quote.customer.ilike(f"%{keyword}%")
        )

    total = q.count()
    items = (
        q.order_by(desc(Quote.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    result = []
    for qo in items:
        result.append({
            "id": qo.id,
            "code": qo.code,
            "customer": qo.customer,
            "total_amount": qo.total_amount,
            "item_count": len(qo.items) if qo.items else 0,
            "status": qo.status,
            "work_order_id": qo.work_order_id,
            "created_at": qo.created_at.isoformat() if qo.created_at else None,
        })
    return result, total


def get_quote_detail(db: Session, quote_id: int) -> dict | None:
    """报价单详情（含关联工单信息）"""
    qo = get_quote(db, quote_id)
    if not qo:
        return None
    return {
        "id": qo.id,
        "code": qo.code,
        "customer": qo.customer,
        "requirement": qo.requirement,
        "items": qo.items or [],
        "total_amount": qo.total_amount,
        "status": qo.status,
        "bom_template_id": qo.bom_template_id,
        "work_order_id": qo.work_order_id,
        "created_at": qo.created_at.isoformat() if qo.created_at else None,
        "updated_at": qo.updated_at.isoformat() if qo.updated_at else None,
    }


def update_quote(db: Session, quote_id: int, data: QuoteUpdate) -> Quote | None:
    """更新报价单（仅草稿和已发送状态可编辑）"""
    qo = get_quote(db, quote_id)
    if not qo:
        return None
    if qo.status not in ("草稿", "已发送"):
        raise ValueError(f"报价单状态为「{qo.status}」，不允许编辑")

    update_data = data.model_dump(exclude_unset=True)
    if "items" in update_data:
        items = update_data["items"]
        update_data["items"] = [item if isinstance(item, dict) else item.model_dump() for item in items]
        update_data["total_amount"] = data.total_amount or sum(i["amount"] for i in update_data["items"])

    for key, value in update_data.items():
        setattr(qo, key, value)

    db.commit()
    db.refresh(qo)
    logger.info("quote_updated", quote_id=quote_id)
    return qo


def delete_quote(db: Session, quote_id: int) -> bool:
    """删除报价单"""
    qo = get_quote(db, quote_id)
    if not qo:
        return False
    db.delete(qo)
    db.commit()
    logger.info("quote_deleted", quote_id=quote_id)
    return True


def update_status(db: Session, quote_id: int, data: QuoteStatusUpdate) -> Quote:
    """状态流转"""
    qo = get_quote(db, quote_id)
    if not qo:
        raise ValueError("报价单不存在")

    valid_targets = VALID_STATUS_TRANSITIONS.get(qo.status, [])
    if data.status not in valid_targets:
        raise ValueError(
            f"状态「{qo.status}」不能流转到「{data.status}」，"
            f"允许的目标状态：{valid_targets}"
        )

    qo.status = data.status
    db.commit()
    db.refresh(qo)
    logger.info("quote_status_changed", quote_id=quote_id, from_status=qo.status, to_status=data.status)
    return qo


def get_quotes_by_status(db: Session) -> dict:
    """按状态统计报价单数量"""
    rows = (
        db.query(Quote.status, db.func.count(Quote.id))
        .group_by(Quote.status)
        .all()
    )
    stats = {"草稿": 0, "已发送": 0, "已确认": 0, "已拒绝": 0, "已转化": 0}
    for status, count in rows:
        stats[status] = count
    return stats
