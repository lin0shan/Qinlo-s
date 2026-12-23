"""审批模块 API

组织 CRUD、审批规则 CRUD、审批实例查询、审批动作、外部回调（预留）。
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.approval import schemas
from app.core.approval.models.approval import ApprovalInstance, ApprovalRule
from app.core.approval.models.organization import Organization
from app.core.approval.services import approval_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/approval", tags=["组织与审批"])


# ===== 组织 =====

@router.get("/organizations")
def list_organizations(db: Session = Depends(get_db)):
    """组织列表（按层级与排序）"""
    items = db.query(Organization).order_by(Organization.level, Organization.sort_order).all()
    return {"items": [schemas.OrganizationOut.model_validate(o) for o in items]}


@router.post("/organizations", status_code=201)
def create_organization(data: schemas.OrganizationCreate, db: Session = Depends(get_db)):
    """新建组织"""
    if db.query(Organization).filter(Organization.code == data.code).first():
        raise HTTPException(409, detail="组织编码已存在")
    org = Organization(**data.model_dump())
    db.add(org)
    db.commit()
    db.refresh(org)
    return schemas.OrganizationOut.model_validate(org)


@router.put("/organizations/{org_id}")
def update_organization(org_id: int, data: schemas.OrganizationUpdate, db: Session = Depends(get_db)):
    """编辑组织"""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(404, detail="组织不存在")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(org, key, value)
    db.commit()
    return schemas.OrganizationOut.model_validate(org)


@router.delete("/organizations/{org_id}")
def delete_organization(org_id: int, db: Session = Depends(get_db)):
    """删除组织（有子组织或用户时拒绝）"""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(404, detail="组织不存在")
    if db.query(Organization).filter(Organization.parent_id == org_id).count():
        raise HTTPException(400, detail="存在子组织，无法删除")
    from app.modules.auth.models.user import User
    if db.query(User).filter(User.org_id == org_id).count():
        raise HTTPException(400, detail="组织下存在用户，无法删除")
    db.delete(org)
    db.commit()
    return {"message": "组织已删除"}


# ===== 审批规则 =====

@router.get("/rules")
def list_rules(doc_type: str | None = None, db: Session = Depends(get_db)):
    """审批规则列表"""
    q = db.query(ApprovalRule)
    if doc_type:
        q = q.filter(ApprovalRule.doc_type == doc_type)
    items = q.order_by(ApprovalRule.doc_type, ApprovalRule.step_no).all()
    return {"items": [schemas.RuleOut.model_validate(r) for r in items]}


@router.post("/rules", status_code=201)
def create_rule(data: schemas.RuleCreate, db: Session = Depends(get_db)):
    """新建审批规则"""
    if data.approver_source not in ("部门负责人", "总经理"):
        raise HTTPException(400, detail="审批来源仅支持部门负责人/总经理")
    exists = db.query(ApprovalRule).filter(
        ApprovalRule.doc_type == data.doc_type, ApprovalRule.step_no == data.step_no
    ).first()
    if exists:
        raise HTTPException(409, detail="该单据类型的此层级规则已存在")
    rule = ApprovalRule(**data.model_dump(), enabled=1)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return schemas.RuleOut.model_validate(rule)


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    """删除审批规则"""
    rule = db.query(ApprovalRule).filter(ApprovalRule.id == rule_id).first()
    if not rule:
        raise HTTPException(404, detail="规则不存在")
    db.delete(rule)
    db.commit()
    return {"message": "规则已删除"}


# ===== 审批实例 =====

@router.get("/instances")
def list_instances(
    doc_type: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """审批实例分页列表"""
    q = db.query(ApprovalInstance)
    if doc_type:
        q = q.filter(ApprovalInstance.doc_type == doc_type)
    if status:
        q = q.filter(ApprovalInstance.status == status)
    total = q.count()
    items = q.order_by(ApprovalInstance.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [approval_service.instance_to_dict(db, i) for i in items],
        "total": total, "page": page, "page_size": page_size,
    }


@router.get("/instances/doc/{doc_type}/{doc_id}")
def get_instance_by_doc(doc_type: str, doc_id: int, db: Session = Depends(get_db)):
    """按单据查询审批实例"""
    instance = approval_service.get_instance(db, doc_type, doc_id)
    if not instance:
        raise HTTPException(404, detail="审批实例不存在")
    return approval_service.instance_to_dict(db, instance)


@router.get("/instances/{instance_id}")
def get_instance(instance_id: int, db: Session = Depends(get_db)):
    """审批实例详情"""
    instance = db.query(ApprovalInstance).filter(ApprovalInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(404, detail="审批实例不存在")
    return approval_service.instance_to_dict(db, instance)


@router.post("/instances/{instance_id}/act")
def act_on_instance(
    instance_id: int,
    data: schemas.ApprovalActionIn,
    request: Request,
    db: Session = Depends(get_db),
):
    """审批动作（当前用户必须为该步骤审批人）"""
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(401, detail="未登录")
    step = approval_service.get_pending_step(db, instance_id)
    if not step:
        raise HTTPException(400, detail="当前实例无待审批步骤")
    try:
        result = approval_service.act_on_step(db, step.id, user["user_id"], data.approved, data.comment)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    return approval_service.instance_to_dict(db, result)


@router.post("/callback/{instance_id}")
def external_callback(instance_id: int, data: schemas.ApprovalActionIn, db: Session = Depends(get_db)):
    """外部审批系统回调（预留，当前按当前步骤审批人处理）"""
    instance = db.query(ApprovalInstance).filter(ApprovalInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(404, detail="审批实例不存在")
    step = approval_service.get_pending_step(db, instance_id)
    if not step or step.approver_id is None:
        raise HTTPException(400, detail="当前实例无待审批步骤或未解析到审批人")
    try:
        result = approval_service.act_on_step(db, step.id, step.approver_id, data.approved, data.comment)
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    return approval_service.instance_to_dict(db, result)
