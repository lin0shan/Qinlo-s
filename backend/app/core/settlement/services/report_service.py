"""应付台账与对账差异分析报表服务

复用 kanban.export_service 的 openpyxl 样式约定，提供：
- 应付台账：按供应商汇总锁定/已付款金额、到期日、逾期状态
- 差异分析：按供应商列出对账差异及原因
- Excel 导出：两套台账各一个 Sheet
"""
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.orm import Session

from app.core.inventory.services.payment_terms import is_overdue
from app.core.settlement.models.reconciliation import PaymentRequest, ReconciliationStatement

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="1989fa", end_color="1989fa", fill_type="solid")
CENTER_ALIGN = Alignment(horizontal="center", vertical="center")


def payable_ledger(db: Session, period: str | None = None) -> list[dict]:
    """应付台账：按付款申请列出供应商、金额、到期日、逾期状态"""
    q = db.query(PaymentRequest)
    if period:
        q = q.filter(PaymentRequest.code.like(f"PA{period.replace('-', '')}%"))
    payments = q.order_by(PaymentRequest.due_date).all()
    result = []
    for p in payments:
        due = p.due_date.date() if p.due_date else None
        result.append({
            "code": p.code,
            "supplier_id": p.supplier_id,
            "supplier_name": p.supplier.name if p.supplier else "",
            "amount": p.amount,
            "status": p.status,
            "due_date": due.isoformat() if due else None,
            "overdue": is_overdue(due) if due and p.status != "已执行" else False,
            "payment_no": p.payment_no,
        })
    return result


def difference_analysis(db: Session, period: str | None = None) -> list[dict]:
    """对账差异分析：按对账单列出发票金额、对账金额、差异"""
    q = db.query(ReconciliationStatement)
    if period:
        q = q.filter(ReconciliationStatement.period == period)
    statements = q.order_by(ReconciliationStatement.created_at.desc()).all()
    return [{
        "code": s.code,
        "period": s.period,
        "supplier_id": s.supplier_id,
        "supplier_name": s.supplier.name if s.supplier else "",
        "final_amount": s.final_amount,
        "invoice_amount": s.invoice_amount,
        "diff": s.diff,
        "status": s.status,
        "remark": s.remark,
    } for s in statements]


def _write_sheet(ws, columns: list[str], rows: list[list]):
    """写入带表头样式的 Sheet"""
    for col_idx, name in enumerate(columns, 1):
        cell = ws.cell(row=1, column=col_idx, value=name)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CENTER_ALIGN
    for row_idx, row in enumerate(rows, 2):
        for col_idx, value in enumerate(row, 1):
            ws.cell(row=row_idx, column=col_idx, value=value)


def export_ledger(db: Session, period: str | None = None) -> bytes:
    """导出应付台账与差异分析 Excel"""
    wb = Workbook()

    ws1 = wb.active
    ws1.title = "应付台账"
    _write_sheet(
        ws1,
        ["申请单号", "供应商", "金额", "状态", "到期日", "是否逾期", "付款流水号"],
        [[r["code"], r["supplier_name"], r["amount"], r["status"],
          r["due_date"] or "", "是" if r["overdue"] else "否", r["payment_no"]]
         for r in payable_ledger(db, period)],
    )

    ws2 = wb.create_sheet("差异分析")
    _write_sheet(
        ws2,
        ["对账单号", "周期", "供应商", "对账金额", "发票金额", "差异", "状态", "备注"],
        [[r["code"], r["period"], r["supplier_name"], r["final_amount"],
          r["invoice_amount"], r["diff"], r["status"], r["remark"]]
         for r in difference_analysis(db, period)],
    )

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
