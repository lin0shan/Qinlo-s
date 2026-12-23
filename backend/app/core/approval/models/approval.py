"""审批流模型

规则表驱动：付款与请购共用一套审批规则与实例。
当前统一两级：部门负责人 → 总经理，不分金额档、不分类别。
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from app.database import Base


class ApprovalRule(Base):
    """审批规则"""

    __tablename__ = "approval_rule"

    id = Column(Integer, primary_key=True, autoincrement=True)
    doc_type = Column(String(50), nullable=False, index=True, comment="单据类型：purchase_request/payment_request")
    step_no = Column(Integer, nullable=False, comment="审批层级：1 部门负责人、2 总经理")
    approver_source = Column(String(20), nullable=False, comment="审批人来源：部门负责人/总经理")
    enabled = Column(Integer, default=1, comment="是否启用")
    created_at = Column(DateTime, default=datetime.now)


class ApprovalInstance(Base):
    """审批实例（一单一实例）"""

    __tablename__ = "approval_instance"

    id = Column(Integer, primary_key=True, autoincrement=True)
    doc_type = Column(String(50), nullable=False, comment="单据类型")
    doc_id = Column(Integer, nullable=False, comment="单据 ID")
    status = Column(String(20), default="审批中", index=True, comment="审批中/通过/驳回/撤回")
    current_step = Column(Integer, default=1, comment="当前审批层级")
    applicant_id = Column(Integer, ForeignKey("user.id"), nullable=False, comment="申请人")
    org_id = Column(Integer, ForeignKey("organization.id"), nullable=True, comment="发起组织")
    amount = Column(Float, nullable=False, comment="审批金额")
    external_ref = Column(String(100), default="", comment="外部审批流水号（预留）")
    created_at = Column(DateTime, default=datetime.now)
    finished_at = Column(DateTime, nullable=True, comment="结束时间")


class ApprovalStep(Base):
    """审批步骤（逐层审批记录）"""

    __tablename__ = "approval_step"

    id = Column(Integer, primary_key=True, autoincrement=True)
    instance_id = Column(Integer, ForeignKey("approval_instance.id"), nullable=False, index=True, comment="审批实例")
    step_no = Column(Integer, nullable=False, comment="层级序号")
    approver_id = Column(Integer, ForeignKey("user.id"), nullable=True, comment="实际审批人")
    approver_source = Column(String(20), nullable=False, comment="审批来源：部门负责人/总经理")
    status = Column(String(20), default="待审批", comment="待审批/通过/驳回/跳过")
    comment = Column(Text, default="", comment="审批意见")
    acted_at = Column(DateTime, nullable=True, comment="审批时间")
    created_at = Column(DateTime, default=datetime.now)
