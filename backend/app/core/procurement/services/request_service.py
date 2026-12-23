"""请购单业务服务。

请购单创建后立即启动统一审批，审批状态由 approval 模块回写。
"""
from datetime import date

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog
from app.core.approval.services import approval_service
from app.core.procurement.models.purchase_request import PurchaseRequest, PurchaseRequestItem
from app.core.procurement.schemas import PurchaseRequestCreate
from app.logging import get_logger

logger = get_logger("operations")


def _generate_request_code(db: Session) -> str:
    """生成请购单编号：PRYYYYMMDDxxx"""
    prefix = f"PR{date.today().strftime('%Y%m%d')}"
    latest = (
        db.query(PurchaseRequest)
        .filter(PurchaseRequest.code.like(f"{prefix}%"))
        .order_by(PurchaseRequest.code.desc())
        .first()
    )
    seq = int(latest.code[10:]) + 1 if latest and latest.code else 1
    return f"{prefix}{seq:03d}"


def request_to_dict(db: Session, request: PurchaseRequest) -> dict:
    """请购单转字典（含审批状态）"""
    instance = approval_service.get_instance(db, "purchase_request", request.id)
    return {
        "id": request.id,
        "code": request.code,
        "title": request.title,
        "applicant_id": request.applicant_id,
        "org_id": request.org_id,
        "status": request.status,
        "approval_status": instance.status if instance else "",
        "approval_instance_id": instance.id if instance else None,
        "total_amount": request.total_amount,
        "needed_date": request.needed_date.isoformat() if request.needed_date else None,
        "remark": request.remark,
        "reject_reason": request.reject_reason,
        "items": [
            {
                "id": item.id,
                "material_id": item.material_id,
                "material_code": item.material.code if item.material else "",
                "material_name": item.material.name if item.material else "",
                "spec": item.spec or (item.material.spec if item.material else ""),
                "qty": item.qty,
                "unit_price": item.unit_price,
                "amount": item.amount,
                "needed_date": item.needed_date.isoformat() if item.needed_date else None,
                "remark": item.remark,
            }
            for item in request.items
        ],
        "created_at": request.created_at.isoformat() if request.created_at else None,
    }


def create_request(
    db: Session,
    data: PurchaseRequestCreate,
    applicant_id: int,
    org_id: int | None,
) -> dict:
    """创建请购单并启动审批"""
    total = sum(item.qty * item.unit_price for item in data.items)
    request = PurchaseRequest(
        code=_generate_request_code(db),
        title=data.title,
        applicant_id=applicant_id,
        org_id=org_id,
        status="审批中",
        total_amount=total,
        needed_date=data.needed_date,
        remark=data.remark,
    )
    db.add(request)
    db.flush()

    for item_data in data.items:
        db.add(PurchaseRequestItem(
            request_id=request.id,
            material_id=item_data.material_id,
            spec=item_data.spec.strip(),
            qty=item_data.qty,
            unit_price=item_data.unit_price,
            amount=item_data.qty * item_data.unit_price,
            needed_date=item_data.needed_date,
            remark=item_data.remark,
        ))

    db.flush()
    approval_service.start_approval(
        db,
        doc_type="purchase_request",
        doc_id=request.id,
        applicant_id=applicant_id,
        org_id=org_id,
        amount=total,
    )
    db.refresh(request)
    logger.info("purchase_request_created", request_id=request.id, code=request.code, total_amount=total)
    return request_to_dict(db, request)


def list_requests(
    db: Session,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """请购单分页列表"""
    q = db.query(PurchaseRequest)
    if status:
        q = q.filter(PurchaseRequest.status == status)
    total = q.count()
    items = (
        q.order_by(PurchaseRequest.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [request_to_dict(db, item) for item in items], total


def get_request(db: Session, request_id: int) -> dict | None:
    """请购单详情"""
    request = db.query(PurchaseRequest).filter(PurchaseRequest.id == request_id).first()
    return request_to_dict(db, request) if request else None


def withdraw_request(db: Session, request_id: int, applicant_id: int) -> dict:
    """申请人撤回审批中的请购单"""
    request = db.query(PurchaseRequest).filter(PurchaseRequest.id == request_id).first()
    if not request:
        raise ValueError("请购单不存在")
    if request.applicant_id != applicant_id:
        raise ValueError("仅申请人可撤回请购单")
    if request.status != "审批中":
        raise ValueError(f"请购单状态为{request.status}，无法撤回")

    request.status = "已撤回"
    approval_service.withdraw_instance(db, "purchase_request", request.id, applicant_id)
    db.add(EntityStatusLog(
        entity_type="purchase_request",
        entity_id=request.id,
        from_status="审批中",
        to_status="已撤回",
        operator=str(applicant_id),
    ))
    db.commit()
    db.refresh(request)
    logger.info("purchase_request_withdrawn", request_id=request.id)
    return request_to_dict(db, request)
