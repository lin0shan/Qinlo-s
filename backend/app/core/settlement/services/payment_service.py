"""付款申请业务逻辑（两级审批：部门负责人 → 总经理）

口径：
- 仅从已锁定对账单生成申请，一单一申请。
- 审批委托 core/approval 实例驱动：创建申请即创建审批实例，审批动作走审批步骤流转。
- 付款状态与审批实例状态同步：待审批 → 已批准 → 已执行；待审批 → 已驳回。
- 到期日 = 开票日 + 账期天数（复用 payment_terms）；此处以对账单 locked_at 为账期起点。
"""
from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.ai_data.services.chain_service import record_status_change
from app.core.approval.services import approval_service
from app.core.inventory.models.supplier import Supplier
from app.core.inventory.services.payment_terms import calc_due_date
from app.core.settlement.models.reconciliation import PaymentRequest, ReconciliationStatement
from app.core.settlement.schemas import PaymentApproveIn, PaymentCreateIn, PaymentExecuteIn
from app.logging import get_logger

logger = get_logger("operations")


def _next_code(db: Session) -> str:
    prefix = f"PA{datetime.now().strftime('%Y%m')}"
    max_code = (
        db.query(func.max(PaymentRequest.code))
        .filter(PaymentRequest.code.like(f"{prefix}%"))
        .scalar()
    )
    seq = int(max_code[len(prefix):]) + 1 if max_code else 1
    return f"{prefix}{seq:03d}"


def create_payment(
    db: Session,
    statement_id: int,
    data: PaymentCreateIn,
    applicant_id: int,
    org_id: int | None = None,
) -> dict | None:
    """从已锁定对账单生成付款申请，并创建两级审批实例"""
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    if not statement:
        return None
    if statement.status != "已锁定":
        raise ValueError(f"对账单状态为{statement.status}，仅已锁定对账单可申请付款")
    exists = db.query(PaymentRequest).filter(PaymentRequest.statement_id == statement_id).first()
    if exists:
        raise ValueError("该对账单已生成付款申请")

    supplier = db.query(Supplier).filter(Supplier.id == statement.supplier_id).first()
    due_date = calc_due_date(statement.locked_at, supplier) if statement.locked_at and supplier else None

    payment = PaymentRequest(
        code=_next_code(db),
        statement_id=statement.id,
        supplier_id=statement.supplier_id,
        org_id=org_id,
        amount=statement.final_amount,
        due_date=due_date,
        status="待审批",
        applicant_id=applicant_id,
        applied_at=datetime.now(),
        remark=data.remark,
    )
    db.add(payment)
    db.flush()
    record_status_change(db, "payment_request", payment.id, "待审批", operator=str(applicant_id))
    # 创建审批实例（部门负责人 → 总经理）
    approval_service.start_approval(
        db, doc_type="payment_request", doc_id=payment.id,
        applicant_id=applicant_id, org_id=org_id, amount=payment.amount,
    )
    db.commit()
    logger.info("payment_created", payment_id=payment.id, statement_id=statement_id, amount=payment.amount)
    return get_payment(db, payment.id)


def list_payments(
    db: Session,
    status: str | None = None,
    supplier_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    q = db.query(PaymentRequest)
    if status:
        q = q.filter(PaymentRequest.status == status)
    if supplier_id is not None:
        q = q.filter(PaymentRequest.supplier_id == supplier_id)
    total = q.count()
    items = q.order_by(PaymentRequest.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return [_to_dict(p) for p in items], total


def get_payment(db: Session, payment_id: int) -> dict | None:
    payment = db.query(PaymentRequest).filter(PaymentRequest.id == payment_id).first()
    return _to_dict(payment) if payment else None


def _to_dict(payment: PaymentRequest) -> dict:
    return {
        "id": payment.id,
        "code": payment.code,
        "statement_id": payment.statement_id,
        "supplier_id": payment.supplier_id,
        "supplier_name": payment.supplier.name if payment.supplier else "",
        "amount": payment.amount,
        "due_date": payment.due_date.isoformat() if payment.due_date else None,
        "status": payment.status,
        "applicant_id": payment.applicant_id,
        "approver_id": payment.approver_id,
        "applied_at": payment.applied_at.isoformat() if payment.applied_at else None,
        "approved_at": payment.approved_at.isoformat() if payment.approved_at else None,
        "executed_at": payment.executed_at.isoformat() if payment.executed_at else None,
        "payment_no": payment.payment_no,
        "reject_reason": payment.reject_reason,
        "remark": payment.remark,
        "created_at": payment.created_at.isoformat() if payment.created_at else None,
    }


def approve_payment(db: Session, payment_id: int, data: PaymentApproveIn, approver_id: int) -> dict | None:
    """审批动作：委托审批实例流转，审批全部通过后同步付款状态为已批准"""
    payment = db.query(PaymentRequest).filter(PaymentRequest.id == payment_id).first()
    if not payment:
        return None
    if payment.status != "待审批":
        raise ValueError(f"付款申请状态为{payment.status}，无法审批")
    if not data.approved and not data.reject_reason.strip():
        raise ValueError("驳回时须填写驳回原因")

    instance = approval_service.get_instance(db, "payment_request", payment_id)
    if not instance:
        raise ValueError("付款申请未关联审批实例")
    step = approval_service.get_pending_step(db, instance.id)
    if not step:
        raise ValueError("审批实例无待审批步骤")

    # 当前步骤审批人校验、状态流转与业务单据同步均由 approval_service 完成
    comment = data.reject_reason.strip() if not data.approved else ""
    result = approval_service.act_on_step(db, step.id, approver_id, data.approved, comment)
    if not result:
        raise ValueError("审批流转失败")

    # 驳回原因写入付款单备注（审批服务只同步状态）
    if not data.approved:
        payment = db.query(PaymentRequest).filter(PaymentRequest.id == payment_id).first()
        if payment:
            payment.reject_reason = data.reject_reason.strip()
            db.commit()
    return get_payment(db, payment_id)


def execute_payment(db: Session, payment_id: int, data: PaymentExecuteIn) -> dict | None:
    """付款执行登记（仅已批准可执行）"""
    payment = db.query(PaymentRequest).filter(PaymentRequest.id == payment_id).first()
    if not payment:
        return None
    if payment.status != "已批准":
        raise ValueError(f"付款申请状态为{payment.status}，无法执行")
    instance = approval_service.get_instance(db, "payment_request", payment_id)
    if not instance or instance.status != "通过":
        raise ValueError("审批未通过，无法执行付款")
    payment.status = "已执行"
    payment.payment_no = data.payment_no
    payment.executed_at = datetime.now()
    record_status_change(db, "payment_request", payment.id, "已执行", from_status="已批准")

    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == payment.statement_id).first()
    if statement:
        statement.status = "已付款"
    db.commit()
    logger.info("payment_executed", payment_id=payment.id, payment_no=data.payment_no)
    return get_payment(db, payment_id)
