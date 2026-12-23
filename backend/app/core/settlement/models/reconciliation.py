"""对账与结算数据模型

ReconciliationStatement: 对账单主表（按月汇总，状态机驱动）
ReconciliationItem: 对账明细（入库/退货/扣款三类）
PaymentRequest: 付款申请（单级审批）
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class ReconciliationStatement(Base):
    """对账单"""

    __tablename__ = "reconciliation_statement"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="对账单号")
    supplier_id = Column(Integer, ForeignKey("supplier.id"), nullable=False, index=True, comment="供应商")
    period = Column(String(7), nullable=False, index=True, comment="对账周期 YYYY-MM")
    goods_amount = Column(Float, default=0, comment="入库金额")
    adjustment_amount = Column(Float, default=0, comment="调整金额（退货/扣款为负）")
    final_amount = Column(Float, default=0, comment="对账金额（入库+调整）")
    invoice_amount = Column(Float, default=0, comment="发票金额")
    diff = Column(Float, default=0, comment="差异（发票-对账）")
    status = Column(String(20), default="生成", index=True, comment="状态：生成/已发送/已确认/差异处理中/已锁定/已付款")
    token_sent_at = Column(DateTime, nullable=True, comment="令牌发送时间")
    confirmed_at = Column(DateTime, nullable=True, comment="供应商确认时间")
    locked_at = Column(DateTime, nullable=True, comment="锁定时间")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    supplier = relationship("Supplier", lazy="joined")
    items = relationship("ReconciliationItem", back_populates="statement", lazy="joined", cascade="all, delete-orphan")


class ReconciliationItem(Base):
    """对账明细"""

    __tablename__ = "reconciliation_item"

    id = Column(Integer, primary_key=True, autoincrement=True)
    statement_id = Column(Integer, ForeignKey("reconciliation_statement.id"), nullable=False, index=True, comment="对账单")
    source_type = Column(String(20), nullable=False, comment="类型：入库/退货/扣款")
    source_id = Column(Integer, nullable=True, comment="关联单据 ID")
    description = Column(String(200), default="", comment="摘要")
    amount = Column(Float, nullable=False, comment="金额（退货/扣款为负）")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)

    statement = relationship("ReconciliationStatement", back_populates="items")


class PaymentRequest(Base):
    """付款申请（单级审批）"""

    __tablename__ = "payment_request"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(50), unique=True, nullable=False, comment="付款申请单号")
    statement_id = Column(Integer, ForeignKey("reconciliation_statement.id"), nullable=False, index=True, comment="锁定对账单")
    supplier_id = Column(Integer, ForeignKey("supplier.id"), nullable=False, index=True, comment="供应商")
    org_id = Column(Integer, nullable=True, index=True, comment="发起组织")
    amount = Column(Float, nullable=False, comment="申请金额")
    due_date = Column(DateTime, nullable=True, comment="应付到期日（开票日+账期）")
    status = Column(String(20), default="待审批", index=True, comment="状态：待审批/已批准/已执行/已驳回")
    applicant_id = Column(Integer, nullable=True, comment="申请人")
    approver_id = Column(Integer, nullable=True, comment="审批人")
    applied_at = Column(DateTime, nullable=True, comment="申请时间")
    approved_at = Column(DateTime, nullable=True, comment="审批时间")
    executed_at = Column(DateTime, nullable=True, comment="付款执行时间")
    payment_no = Column(String(100), default="", comment="付款流水号")
    reject_reason = Column(Text, default="", comment="驳回原因")
    remark = Column(Text, default="", comment="备注")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    statement = relationship("ReconciliationStatement", lazy="joined")
    supplier = relationship("Supplier", lazy="joined")
