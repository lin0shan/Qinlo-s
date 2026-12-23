"""采购计划单业务服务。

计划单从已批准请购单生成，同类物料合并；下发时复用采购单创建服务。
"""
from collections import defaultdict
from datetime import date

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog
from app.core.inventory.schemas import PurchaseItemCreate, PurchaseOrderCreate
from app.core.inventory.services import purchase_service
from app.core.procurement.models.purchase_plan import PurchasePlan, PurchasePlanItem
from app.core.procurement.models.purchase_request import PurchaseRequest
from app.core.procurement.schemas import PurchasePlanCreate
from app.logging import get_logger

logger = get_logger("operations")


def _generate_plan_code(db: Session) -> str:
    """生成计划单编号：PPYYYYMMDDxxx"""
    prefix = f"PP{date.today().strftime('%Y%m%d')}"
    latest = (
        db.query(PurchasePlan)
        .filter(PurchasePlan.code.like(f"{prefix}%"))
        .order_by(PurchasePlan.code.desc())
        .first()
    )
    seq = int(latest.code[10:]) + 1 if latest and latest.code else 1
    return f"{prefix}{seq:03d}"


def _parse_ids(value: str) -> set[int]:
    """解析逗号分隔的 ID 列表"""
    return {int(part) for part in value.split(",") if part.strip().isdigit()}


def plan_to_dict(db: Session, plan: PurchasePlan) -> dict:
    """计划单转字典"""
    return {
        "id": plan.id,
        "code": plan.code,
        "supplier_id": plan.supplier_id,
        "supplier_name": plan.supplier.name if plan.supplier else "",
        "status": plan.status,
        "total_amount": plan.total_amount,
        "source_request_ids": plan.source_request_ids,
        "promised_date": plan.promised_date.isoformat() if plan.promised_date else None,
        "purchase_order_id": plan.purchase_order_id,
        "remark": plan.remark,
        "items": [
            {
                "id": item.id,
                "material_id": item.material_id,
                "material_name": item.material.name if item.material else "",
                "qty": item.qty,
                "unit_price": item.unit_price,
                "amount": item.amount,
                "source_request_ids": item.source_request_ids,
            }
            for item in plan.items
        ],
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
    }


def create_from_requests(db: Session, data: PurchasePlanCreate) -> dict:
    """从已批准请购单生成采购计划单，同类物料合并"""
    request_ids = list(dict.fromkeys(data.request_ids))
    requests = db.query(PurchaseRequest).filter(PurchaseRequest.id.in_(request_ids)).all()
    if len(requests) != len(request_ids):
        raise ValueError("部分请购单不存在")
    for request in requests:
        if request.status != "已通过":
            raise ValueError(f"请购单 {request.code} 未审批通过，无法生成计划单")

    used: set[int] = set()
    for plan in db.query(PurchasePlan).all():
        used.update(_parse_ids(plan.source_request_ids))
    overlap = used.intersection(request_ids)
    if overlap:
        raise ValueError(f"请购单 {sorted(overlap)} 已生成计划单")

    groups: dict[int, dict] = defaultdict(lambda: {
        "qty": 0,
        "amount": 0.0,
        "unit_price": 0.0,
        "source_request_ids": [],
        "remark": "",
    })
    for request in requests:
        for item in request.items:
            group = groups[item.material_id]
            group["qty"] += item.qty
            group["amount"] += item.amount
            group["unit_price"] = item.unit_price
            group["source_request_ids"].append(request.id)
            if item.remark:
                group["remark"] = item.remark

    total = sum(group["amount"] for group in groups.values())
    plan = PurchasePlan(
        code=_generate_plan_code(db),
        supplier_id=data.supplier_id,
        status="待下发",
        total_amount=total,
        source_request_ids=",".join(str(item) for item in request_ids),
        promised_date=data.promised_date,
        remark=data.remark,
    )
    db.add(plan)
    db.flush()

    for material_id, group in groups.items():
        db.add(PurchasePlanItem(
            plan_id=plan.id,
            material_id=material_id,
            qty=group["qty"],
            unit_price=group["unit_price"],
            amount=group["amount"],
            source_request_ids=",".join(str(item) for item in group["source_request_ids"]),
            remark=group["remark"],
        ))

    db.add(EntityStatusLog(
        entity_type="purchase_plan",
        entity_id=plan.id,
        from_status=None,
        to_status="待下发",
        operator="system",
    ))
    db.commit()
    db.refresh(plan)
    logger.info("purchase_plan_created", plan_id=plan.id, code=plan.code, source_count=len(request_ids))
    return plan_to_dict(db, plan)


def issue_plan(db: Session, plan_id: int) -> dict:
    """计划单下发生成采购单"""
    plan = db.query(PurchasePlan).filter(PurchasePlan.id == plan_id).first()
    if not plan:
        raise ValueError("计划单不存在")
    if plan.status != "待下发":
        raise ValueError(f"计划单状态为{plan.status}，无法下发")
    if not plan.items:
        raise ValueError("计划单无明细，无法下发")

    order = purchase_service.create_purchase_order(
        db,
        PurchaseOrderCreate(
            supplier_id=plan.supplier_id,
            items=[
                PurchaseItemCreate(
                    material_id=item.material_id,
                    qty=item.qty,
                    unit_price=item.unit_price,
                )
                for item in plan.items
            ],
            remark=f"由计划单 {plan.code} 下发",
        ),
    )
    order.plan_id = plan.id
    order.collab_status = "已下发"
    order.promised_date = plan.promised_date
    plan.status = "已下发"
    plan.purchase_order_id = order.id
    db.add(EntityStatusLog(
        entity_type="purchase_order",
        entity_id=order.id,
        from_status=None,
        to_status="已下发",
        operator="system",
    ))
    db.commit()
    db.refresh(plan)
    logger.info("purchase_plan_issued", plan_id=plan.id, order_id=order.id)
    return plan_to_dict(db, plan)


def list_plans(db: Session, page: int = 1, page_size: int = 20) -> tuple[list[dict], int]:
    """计划单分页列表"""
    q = db.query(PurchasePlan)
    total = q.count()
    items = (
        q.order_by(PurchasePlan.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [plan_to_dict(db, item) for item in items], total


def get_plan(db: Session, plan_id: int) -> dict | None:
    """计划单详情"""
    plan = db.query(PurchasePlan).filter(PurchasePlan.id == plan_id).first()
    return plan_to_dict(db, plan) if plan else None
