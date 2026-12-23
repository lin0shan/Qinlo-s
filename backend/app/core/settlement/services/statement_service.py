"""对账单业务逻辑

口径：
- 按月汇总，入库金额取状态为已入库/已核对且 actual_date 落在周期内的采购单。
- 调整项为退货/扣款，金额为负。
- 差异 = 发票金额 - 对账金额，|差异| > 0.01 需填写原因（复用发票核对阈值）。
- 状态机：生成 → 已发送 → 已确认 → 差异处理中 → 已锁定 → 已付款，锁定后不可修改。
"""
from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.ai_data.services.chain_service import record_status_change
from app.core.inventory.models.purchase import PurchaseOrder
from app.core.inventory.services.invoice_service import DIFF_THRESHOLD
from app.core.settlement.models.reconciliation import (
    ReconciliationItem,
    ReconciliationStatement,
)
from app.core.settlement.schemas import (
    AdjustmentIn,
    DiffHandleIn,
    StatementGenerateIn,
    StatementUpdateIn,
)
from app.logging import get_logger

logger = get_logger("operations")

# 参与对账的采购单状态
INBOUND_STATUSES = ("已入库", "已核对")
# 允许修改的状态（锁定后拒绝）
EDITABLE_STATUSES = ("生成", "已发送", "已确认", "差异处理中")


def _period_range(period: str) -> tuple[datetime, datetime]:
    """解析周期 YYYY-MM 为 [月初, 次月初)"""
    year, month = int(period[:4]), int(period[5:7])
    start = datetime(year, month, 1)
    if month == 12:
        end = datetime(year + 1, 1, 1)
    else:
        end = datetime(year, month + 1, 1)
    return start, end


def _next_code(db: Session, period: str) -> str:
    """生成对账单号 RS + 周期 + 3 位序号"""
    prefix = f"RS{period.replace('-', '')}"
    max_code = (
        db.query(func.max(ReconciliationStatement.code))
        .filter(ReconciliationStatement.code.like(f"{prefix}%"))
        .scalar()
    )
    seq = int(max_code[len(prefix):]) + 1 if max_code else 1
    return f"{prefix}{seq:03d}"


def generate_statements(db: Session, data: StatementGenerateIn) -> list[dict]:
    """按周期生成对账单（按供应商分组）

    同一供应商同一周期已存在对账单则跳过，避免重复生成。
    """
    start, end = _period_range(data.period)
    query = db.query(PurchaseOrder).filter(
        PurchaseOrder.status.in_(INBOUND_STATUSES),
        PurchaseOrder.actual_date >= start,
        PurchaseOrder.actual_date < end,
    )
    if data.supplier_id is not None:
        query = query.filter(PurchaseOrder.supplier_id == data.supplier_id)

    orders = query.all()
    by_supplier: dict[int, list[PurchaseOrder]] = {}
    for order in orders:
        if order.supplier_id is None:
            continue
        by_supplier.setdefault(order.supplier_id, []).append(order)

    results = []
    try:
        for supplier_id, supplier_orders in by_supplier.items():
            exists = (
                db.query(ReconciliationStatement)
                .filter(
                    ReconciliationStatement.supplier_id == supplier_id,
                    ReconciliationStatement.period == data.period,
                )
                .first()
            )
            if exists:
                continue

            goods_amount = round(sum(o.total_amount for o in supplier_orders), 2)
            statement = ReconciliationStatement(
                code=_next_code(db, data.period),
                supplier_id=supplier_id,
                period=data.period,
                goods_amount=goods_amount,
                final_amount=goods_amount,
                status="生成",
            )
            db.add(statement)
            db.flush()

            for order in supplier_orders:
                db.add(ReconciliationItem(
                    statement_id=statement.id,
                    source_type="入库",
                    source_id=order.id,
                    description=f"采购入库 {order.code}",
                    amount=order.total_amount,
                ))

            record_status_change(db, "reconciliation_statement", statement.id, "生成")
            results.append({"id": statement.id, "code": statement.code, "supplier_id": supplier_id})
        db.commit()
        logger.info("statements_generated", period=data.period, count=len(results))
    except Exception:
        db.rollback()
        raise
    return results


def list_statements(
    db: Session,
    period: str | None = None,
    supplier_id: int | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """对账单分页列表"""
    q = db.query(ReconciliationStatement)
    if period:
        q = q.filter(ReconciliationStatement.period == period)
    if supplier_id is not None:
        q = q.filter(ReconciliationStatement.supplier_id == supplier_id)
    if status:
        q = q.filter(ReconciliationStatement.status == status)
    total = q.count()
    items = q.order_by(ReconciliationStatement.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return [_to_dict(s) for s in items], total


def get_statement(db: Session, statement_id: int) -> dict | None:
    """对账单详情"""
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    return _to_dict(statement) if statement else None


def _to_dict(statement: ReconciliationStatement) -> dict:
    return {
        "id": statement.id,
        "code": statement.code,
        "supplier_id": statement.supplier_id,
        "supplier_name": statement.supplier.name if statement.supplier else "",
        "period": statement.period,
        "goods_amount": statement.goods_amount,
        "adjustment_amount": statement.adjustment_amount,
        "final_amount": statement.final_amount,
        "invoice_amount": statement.invoice_amount,
        "diff": statement.diff,
        "status": statement.status,
        "confirmed_at": statement.confirmed_at.isoformat() if statement.confirmed_at else None,
        "locked_at": statement.locked_at.isoformat() if statement.locked_at else None,
        "remark": statement.remark,
        "items": [
            {
                "id": item.id,
                "source_type": item.source_type,
                "source_id": item.source_id,
                "description": item.description,
                "amount": item.amount,
                "remark": item.remark,
            }
            for item in statement.items
        ],
        "created_at": statement.created_at.isoformat() if statement.created_at else None,
    }


def _check_editable(statement: ReconciliationStatement) -> None:
    """校验对账单是否可修改（锁定后不可修改）"""
    if statement.status not in EDITABLE_STATUSES:
        raise ValueError(f"对账单状态为{statement.status}，不可修改")


def _recalc(statement: ReconciliationStatement, db: Session) -> None:
    """重算金额与差异"""
    goods = round(sum(i.amount for i in statement.items if i.source_type == "入库"), 2)
    adjustment = round(sum(i.amount for i in statement.items if i.source_type in ("退货", "扣款")), 2)
    statement.goods_amount = goods
    statement.adjustment_amount = adjustment
    statement.final_amount = round(goods + adjustment, 2)
    statement.diff = round(statement.invoice_amount - statement.final_amount, 2)
    db.flush()


def add_adjustment(db: Session, statement_id: int, data: AdjustmentIn) -> dict | None:
    """添加退货/扣款调整项"""
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    if not statement:
        return None
    _check_editable(statement)
    if data.source_type not in ("退货", "扣款"):
        raise ValueError("调整项类型仅支持退货/扣款")
    if data.amount >= 0:
        raise ValueError("调整项金额须为负数")
    try:
        db.add(ReconciliationItem(
            statement_id=statement.id,
            source_type=data.source_type,
            source_id=data.source_id,
            description=data.description,
            amount=data.amount,
            remark=data.remark,
        ))
        db.flush()
        _recalc(statement, db)
        db.commit()
        return get_statement(db, statement_id)
    except Exception:
        db.rollback()
        raise


def update_statement(db: Session, statement_id: int, data: StatementUpdateIn) -> dict | None:
    """编辑对账单备注"""
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    if not statement:
        return None
    _check_editable(statement)
    if data.remark is not None:
        statement.remark = data.remark
    db.commit()
    return get_statement(db, statement_id)


def mark_sent(db: Session, statement_id: int) -> dict | None:
    """标记已发送（生成令牌链接由 T1.3 路由完成）"""
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    if not statement:
        return None
    _check_editable(statement)
    statement.status = "已发送"
    statement.token_sent_at = datetime.now()
    record_status_change(db, "reconciliation_statement", statement.id, "已发送", from_status="生成")
    db.commit()
    return get_statement(db, statement_id)


def supplier_confirm(db: Session, statement_id: int) -> dict | None:
    """供应商确认（仅已发送状态可确认）"""
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    if not statement:
        return None
    if statement.status != "已发送":
        raise ValueError(f"对账单状态为{statement.status}，无法确认")
    statement.status = "已确认"
    statement.confirmed_at = datetime.now()
    record_status_change(db, "reconciliation_statement", statement.id, "已确认", from_status="已发送")
    db.commit()
    return get_statement(db, statement_id)


def handle_diff(db: Session, statement_id: int, data: DiffHandleIn) -> dict | None:
    """差异处理：录入发票金额与差异原因，复用 0.01 元阈值

    Returns:
        需要差异原因时返回 need_reason=True，不落库
    """
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    if not statement:
        return None
    _check_editable(statement)
    old_status = statement.status
    statement.invoice_amount = round(data.invoice_amount, 2)
    _recalc(statement, db)
    if abs(statement.diff) > DIFF_THRESHOLD and not data.diff_reason.strip():
        # 回滚前先保存差异值，避免 rollback 重置对象状态后返回错误数值
        diff_value = statement.diff
        invoice_value = statement.invoice_amount
        db.rollback()
        return {"need_reason": True, "diff": diff_value, "invoice_amount": invoice_value}
    statement.status = "差异处理中"
    if abs(statement.diff) > DIFF_THRESHOLD:
        statement.remark = f"{statement.remark} 差异原因：{data.diff_reason.strip()}".strip()
    record_status_change(db, "reconciliation_statement", statement.id, "差异处理中", from_status=old_status)
    db.commit()
    return get_statement(db, statement_id)


def lock_statement(db: Session, statement_id: int) -> dict | None:
    """锁定对账单（锁定后不可修改）"""
    statement = db.query(ReconciliationStatement).filter(ReconciliationStatement.id == statement_id).first()
    if not statement:
        return None
    if statement.status not in ("已确认", "差异处理中"):
        raise ValueError(f"对账单状态为{statement.status}，无法锁定")
    statement.status = "已锁定"
    statement.locked_at = datetime.now()
    record_status_change(db, "reconciliation_statement", statement.id, "已锁定", from_status="差异处理中")
    db.commit()
    logger.info("statement_locked", statement_id=statement.id, code=statement.code)
    return get_statement(db, statement_id)
