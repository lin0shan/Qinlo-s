"""账期计算服务

口径（已确认）：结算方式=月结，账期起点=开票日（invoice_date），
应付到期日 = 开票日 + 账期天数（默认 30 天），逾期判断为 今天 > 到期日。
"""
from datetime import date, datetime, timedelta

from app.core.inventory.models.supplier import Supplier


def calc_due_date(invoice_date: datetime | date, supplier: Supplier) -> date:
    """计算应付到期日

    Args:
        invoice_date: 开票日期
        supplier: 供应商（读取 payment_terms_days）

    Returns:
        应付到期日
    """
    if isinstance(invoice_date, datetime):
        base = invoice_date.date()
    else:
        base = invoice_date
    days = supplier.payment_terms_days or 30
    return base + timedelta(days=days)


def is_overdue(due_date: date, today: date | None = None) -> bool:
    """是否逾期：今天 > 到期日"""
    today = today or date.today()
    return today > due_date
