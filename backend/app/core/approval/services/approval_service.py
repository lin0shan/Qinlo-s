"""审批流业务服务

口径（用户确认 2026-12-22）：
- 付款与请购统一两级审批：部门负责人 → 总经理，不分金额档、不分类别。
- 部门负责人取申请人所属组织的 manager_user_id；总经理取根组织（parent_id 为空）的 manager_user_id。
- 经办人是流程起点（申请人），不参与审批动作；审批步骤只记录两级。
- 无匹配规则时默认一级总经理审批，避免审批链断裂。
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.ai_data.models.data_chain import EntityStatusLog
from app.core.approval.models.approval import ApprovalInstance, ApprovalRule, ApprovalStep
from app.core.approval.models.organization import Organization
from app.logging import get_logger

logger = get_logger("operations")


def _root_org(db: Session) -> Organization | None:
    """取根组织（总经理）"""
    return db.query(Organization).filter(Organization.parent_id.is_(None)).first()


def _resolve_approver(db: Session, source: str, applicant_org_id: int | None) -> int | None:
    """按审批来源解析具体审批人 user_id"""
    if source == "部门负责人":
        if applicant_org_id is None:
            return None
        org = db.query(Organization).filter(Organization.id == applicant_org_id).first()
        return org.manager_user_id if org else None
    if source == "总经理":
        root = _root_org(db)
        return root.manager_user_id if root else None
    return None


def start_approval(
    db: Session,
    doc_type: str,
    doc_id: int,
    applicant_id: int,
    org_id: int | None,
    amount: float,
) -> ApprovalInstance:
    """创建审批实例与步骤

    规则按 doc_type 取启用规则并按 step_no 排序；解析每级审批人写入步骤。
    """
    rules = (
        db.query(ApprovalRule)
        .filter(ApprovalRule.doc_type == doc_type, ApprovalRule.enabled == 1)
        .order_by(ApprovalRule.step_no)
        .all()
    )
    if not rules:
        # 无规则时默认一级总经理审批，避免审批链断裂
        rules = [ApprovalRule(doc_type=doc_type, step_no=1, approver_source="总经理", enabled=1)]

    instance = ApprovalInstance(
        doc_type=doc_type,
        doc_id=doc_id,
        status="审批中",
        current_step=1,
        applicant_id=applicant_id,
        org_id=org_id,
        amount=amount,
    )
    db.add(instance)
    db.flush()

    for rule in rules:
        db.add(ApprovalStep(
            instance_id=instance.id,
            step_no=rule.step_no,
            approver_id=_resolve_approver(db, rule.approver_source, org_id),
            approver_source=rule.approver_source,
            status="待审批",
        ))

    db.flush()
    db.add(EntityStatusLog(
        entity_type="approval_instance",
        entity_id=instance.id,
        from_status=None,
        to_status="审批中",
        operator=str(applicant_id),
    ))
    db.commit()
    logger.info("approval_started", doc_type=doc_type, doc_id=doc_id, steps=len(rules))
    return instance


def get_pending_step(db: Session, instance_id: int) -> ApprovalStep | None:
    """取当前待审批步骤"""
    return (
        db.query(ApprovalStep)
        .filter(ApprovalStep.instance_id == instance_id, ApprovalStep.status == "待审批")
        .order_by(ApprovalStep.step_no)
        .first()
    )


def get_instance(db: Session, doc_type: str, doc_id: int) -> ApprovalInstance | None:
    """按单据查询审批实例"""
    return (
        db.query(ApprovalInstance)
        .filter(ApprovalInstance.doc_type == doc_type, ApprovalInstance.doc_id == doc_id)
        .first()
    )


def withdraw_instance(db: Session, doc_type: str, doc_id: int, applicant_id: int) -> ApprovalInstance:
    """申请人撤回审批实例，待审批步骤标记跳过"""
    instance = get_instance(db, doc_type, doc_id)
    if not instance:
        raise ValueError("审批实例不存在")
    if instance.status != "审批中":
        raise ValueError(f"审批实例状态为{instance.status}，无法撤回")
    if instance.applicant_id != applicant_id:
        raise ValueError("仅申请人可撤回审批")

    instance.status = "撤回"
    instance.finished_at = datetime.now()
    steps = (
        db.query(ApprovalStep)
        .filter(ApprovalStep.instance_id == instance.id, ApprovalStep.status == "待审批")
        .all()
    )
    for step in steps:
        step.status = "跳过"
    db.add(EntityStatusLog(
        entity_type="approval_instance",
        entity_id=instance.id,
        from_status="审批中",
        to_status="撤回",
        operator=str(applicant_id),
    ))
    db.commit()
    logger.info("approval_withdrawn", doc_type=doc_type, doc_id=doc_id, applicant_id=applicant_id)
    return instance


def act_on_step(
    db: Session,
    step_id: int,
    approver_id: int,
    approved: bool,
    comment: str = "",
) -> ApprovalInstance | None:
    """审批动作：通过则流转到下一级或结束，驳回则终止实例

    校验审批人必须是该步骤解析出的 approver_id。
    """
    step = db.query(ApprovalStep).filter(ApprovalStep.id == step_id).first()
    if not step:
        return None
    if step.status != "待审批":
        raise ValueError(f"审批步骤状态为{step.status}，无法处理")
    if step.approver_id is None:
        raise ValueError("该审批步骤未解析到审批人，请检查组织负责人配置")
    if step.approver_id != approver_id:
        raise ValueError(f"无权审批：当前步骤审批人为 user_id={step.approver_id}")

    instance = db.query(ApprovalInstance).filter(ApprovalInstance.id == step.instance_id).first()
    if not instance or instance.status != "审批中":
        raise ValueError("审批实例不存在或已结束")

    step.approver_id = approver_id
    step.status = "通过" if approved else "驳回"
    step.comment = comment.strip()
    step.acted_at = datetime.now()
    db.flush()

    # 在内存级判断下一级，避免依赖会额外 commit 的辅助函数打断事务
    remaining = (
        db.query(ApprovalStep)
        .filter(
            ApprovalStep.instance_id == instance.id,
            ApprovalStep.status == "待审批",
        )
        .order_by(ApprovalStep.step_no)
        .first()
    )

    if approved and remaining:
        to_status = f"审批中-第{remaining.step_no}级"
        instance.current_step = remaining.step_no
    elif approved:
        to_status = "通过"
        instance.status = "通过"
        instance.finished_at = datetime.now()
    else:
        to_status = "驳回"
        instance.status = "驳回"
        instance.finished_at = datetime.now()

    # 状态变更日志在事务内构造
    db.add(EntityStatusLog(
        entity_type="approval_instance",
        entity_id=instance.id,
        from_status="审批中",
        to_status=to_status,
        operator=str(approver_id),
    ))

    # 审批终结时同步业务单据状态（付款申请 / 请购单）
    _sync_business_doc(db, instance, approver_id, to_status, comment)

    db.commit()
    logger.info("approval_acted", step_id=step_id, approved=approved, approver_id=approver_id, to_status=to_status)
    return instance


def _sync_business_doc(
    db: Session,
    instance: ApprovalInstance,
    approver_id: int,
    to_status: str,
    comment: str = "",
) -> None:
    """审批终结时同步业务单据状态与审批人信息"""
    if to_status == "审批中":
        return
    if instance.doc_type == "payment_request":
        from app.core.settlement.models.reconciliation import PaymentRequest
        payment = db.query(PaymentRequest).filter(PaymentRequest.id == instance.doc_id).first()
        if payment:
            payment.approver_id = approver_id
            payment.approved_at = datetime.now()
            if to_status == "通过":
                payment.status = "已批准"
            elif to_status == "驳回":
                payment.status = "已驳回"
                payment.reject_reason = comment
            db.add(EntityStatusLog(
                entity_type="payment_request",
                entity_id=payment.id,
                from_status="待审批",
                to_status=payment.status,
                operator=str(approver_id),
            ))
        return

    if instance.doc_type == "purchase_request":
        from app.core.procurement.models.purchase_request import PurchaseRequest
        request = db.query(PurchaseRequest).filter(PurchaseRequest.id == instance.doc_id).first()
        if request:
            request.status = "已通过" if to_status == "通过" else "已驳回"
            request.reject_reason = comment if to_status == "驳回" else ""
            db.add(EntityStatusLog(
                entity_type="purchase_request",
                entity_id=request.id,
                from_status="审批中",
                to_status=request.status,
                operator=str(approver_id),
            ))


def instance_to_dict(db: Session, instance: ApprovalInstance) -> dict:
    """审批实例转字典（含步骤）"""
    steps = (
        db.query(ApprovalStep)
        .filter(ApprovalStep.instance_id == instance.id)
        .order_by(ApprovalStep.step_no)
        .all()
    )
    return {
        "id": instance.id,
        "doc_type": instance.doc_type,
        "doc_id": instance.doc_id,
        "status": instance.status,
        "current_step": instance.current_step,
        "applicant_id": instance.applicant_id,
        "org_id": instance.org_id,
        "amount": instance.amount,
        "external_ref": instance.external_ref,
        "created_at": instance.created_at.isoformat() if instance.created_at else None,
        "finished_at": instance.finished_at.isoformat() if instance.finished_at else None,
        "steps": [
            {
                "id": s.id,
                "step_no": s.step_no,
                "approver_id": s.approver_id,
                "approver_source": s.approver_source,
                "status": s.status,
                "comment": s.comment,
                "acted_at": s.acted_at.isoformat() if s.acted_at else None,
            }
            for s in steps
        ],
    }
