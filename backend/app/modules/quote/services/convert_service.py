"""报价转工单服务

已确认的报价一键转化为工单，自动填充客户、需求、报价信息。
"""

from datetime import date

from sqlalchemy.orm import Session

from app.core.kanban.models.work_order import WorkOrder
from app.logging import get_logger
from app.modules.quote.models.quote import Quote

logger = get_logger("operations")


def convert_quote_to_work_order(db: Session, quote_id: int) -> WorkOrder:
    """已确认报价转工单

    创建工单并填充客户/需求/报价信息，报价状态设为"已转化"。
    """
    qo = db.query(Quote).filter(Quote.id == quote_id).first()
    if not qo:
        raise ValueError("报价单不存在")
    if qo.status != "已确认":
        raise ValueError(f"仅已确认的报价可转工单，当前状态：{qo.status}")
    if qo.work_order_id:
        raise ValueError(f"该报价已转为工单（工单ID: {qo.work_order_id}）")

    # 生成工单编号
    today_str = date.today().strftime("%Y%m%d")
    prefix = f"WO{today_str}"
    latest = (
        db.query(WorkOrder)
        .filter(WorkOrder.code.like(f"{prefix}%"))
        .order_by(WorkOrder.code.desc())
        .first()
    )
    seq = int(latest.code[10:]) + 1 if latest and latest.code else 1
    code = f"{prefix}{seq:03d}"

    work_order = WorkOrder(
        code=code,
        title=f"{qo.customer} - {qo.requirement}" if qo.customer else qo.requirement or "报价转工单",
        customer=qo.customer,
        requirement=qo.requirement,
        quote=qo.total_amount,
        status="待开工",
    )
    db.add(work_order)
    db.flush()

    qo.work_order_id = work_order.id
    qo.status = "已转化"

    db.commit()
    db.refresh(work_order)

    logger.info(
        "quote_converted",
        quote_id=quote_id,
        work_order_id=work_order.id,
        work_order_code=code,
    )
    return work_order
