"""合同管理业务逻辑

提供合同 CRUD、附件上传、工单关联等功能。
"""
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.logging import get_logger
from app.modules.contract.models.contract import Contract
from app.modules.contract.schemas import ContractCreate, ContractUpdate

logger = get_logger("operations")

UPLOAD_DIR = Path("uploads/contracts")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _contract_to_dict(c: Contract) -> dict:
    """模型转字典"""
    days = None
    if c.end_date:
        delta = c.end_date.replace(tzinfo=UTC) - datetime.now(UTC)
        days = delta.days

    return {
        "id": c.id,
        "code": c.code,
        "party_a": c.party_a,
        "party_b": c.party_b,
        "amount": c.amount,
        "start_date": c.start_date.isoformat() if c.start_date else None,
        "end_date": c.end_date.isoformat() if c.end_date else None,
        "work_order_id": c.work_order_id,
        "work_order_code": "",
        "status": c.status,
        "file_path": c.file_path,
        "remark": c.remark,
        "days_until_expiry": days,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


def list_contracts(
    db: Session,
    status: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """合同分页列表"""
    q = db.query(Contract)

    if status:
        q = q.filter(Contract.status == status)
    if keyword:
        q = q.filter(
            Contract.code.ilike(f"%{keyword}%")
            | Contract.party_a.ilike(f"%{keyword}%")
            | Contract.party_b.ilike(f"%{keyword}%")
        )

    total = q.count()
    items = (
        q.order_by(desc(Contract.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return [_contract_to_dict(c) for c in items], total


def get_contract(db: Session, contract_id: int) -> dict | None:
    """合同详情"""
    c = db.query(Contract).filter(Contract.id == contract_id).first()
    if not c:
        return None

    result = _contract_to_dict(c)
    if c.work_order_id:
        from app.core.kanban.models.work_order import WorkOrder
        wo = db.query(WorkOrder).filter(WorkOrder.id == c.work_order_id).first()
        if wo:
            result["work_order_code"] = wo.code

    return result


def create_contract(db: Session, data: ContractCreate) -> Contract:
    """创建合同"""
    contract = Contract(
        code=data.code,
        party_a=data.party_a,
        party_b=data.party_b,
        amount=data.amount,
        start_date=data.start_date,
        end_date=data.end_date,
        work_order_id=data.work_order_id,
        remark=data.remark,
    )
    db.add(contract)
    db.commit()
    db.refresh(contract)
    logger.info("contract_created", contract_id=contract.id, code=contract.code)
    return contract


def update_contract(db: Session, contract_id: int, data: ContractUpdate) -> Contract | None:
    """更新合同"""
    c = db.query(Contract).filter(Contract.id == contract_id).first()
    if not c:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(c, key, value)

    db.commit()
    db.refresh(c)
    logger.info("contract_updated", contract_id=contract_id)
    return c


def delete_contract(db: Session, contract_id: int) -> bool:
    """删除合同"""
    c = db.query(Contract).filter(Contract.id == contract_id).first()
    if not c:
        return False

    db.delete(c)
    db.commit()
    logger.info("contract_deleted", contract_id=contract_id)
    return True


def upload_contract_file(db: Session, contract_id: int, file_data: bytes, filename: str) -> dict | None:
    """上传合同附件"""
    c = db.query(Contract).filter(Contract.id == contract_id).first()
    if not c:
        return None

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    safe_name = f"{contract_id}_{timestamp}_{filename}"
    file_path = UPLOAD_DIR / safe_name
    file_path.write_bytes(file_data)

    c.file_path = str(file_path)
    db.commit()
    logger.info("contract_file_uploaded", contract_id=contract_id, file_path=str(file_path))
    return {"file_path": str(file_path)}


def get_linkable_work_orders(db: Session) -> list[dict]:
    """获取可关联的工单列表"""
    try:
        from app.core.kanban.models.work_order import WorkOrder
        orders = (
            db.query(WorkOrder)
            .order_by(desc(WorkOrder.created_at))
            .limit(200)
            .all()
        )
        return [
            {"id": o.id, "code": o.code, "title": o.title, "status": o.status}
            for o in orders
        ]
    except ImportError:
        return []
