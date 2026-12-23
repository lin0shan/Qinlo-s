"""发票数据模型

Invoice: 发票（含发票号、供应商、开票日期、税额、价税合计、核对状态）
与采购单的关联通过 purchase_order.invoice_id 实现（一对多）。
"""

from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Invoice(Base):
    """发票"""

    __tablename__ = "invoice"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_no = Column(String(100), nullable=False, comment="发票号")
    supplier_id = Column(Integer, ForeignKey("supplier.id"), nullable=True, comment="供应商")
    invoice_date = Column(DateTime, nullable=False, comment="开票日期")
    tax_amount = Column(Float, default=0, comment="税额")
    total_with_tax = Column(Float, nullable=False, comment="价税合计")
    status = Column(String(20), default="待核对", comment="状态：待核对/已核对")
    remark = Column(Text, default="", comment="备注")
    diff_reason = Column(Text, default="", comment="差异原因（差异 > 阈值时填写）")
    created_at = Column(DateTime, default=datetime.now)

    supplier = relationship("Supplier", lazy="joined")
