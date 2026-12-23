"""供应商数据模型"""

from sqlalchemy import Column, Integer, String, Text

from app.database import Base


class Supplier(Base):
    __tablename__ = "supplier"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False, comment="供应商名称")
    contact = Column(String(100), default="", comment="联系人")
    phone = Column(String(30), default="", comment="电话")
    tax_no = Column(String(50), default="", comment="税号")
    lead_days = Column(Integer, default=0, comment="采购提前期（天，智能提醒下单用）")
    settlement_method = Column(String(20), default="月结", comment="结算方式（当前固定月结）")
    payment_terms_days = Column(Integer, default=30, comment="账期天数（自开票日起算）")
    invoice_title = Column(String(200), default="", comment="开票抬头")
    invoice_tax_no = Column(String(50), default="", comment="开票税号")
    bank_name = Column(String(100), default="", comment="开户行")
    bank_account = Column(String(100), default="", comment="银行账号（脱敏显示）")
    remark = Column(Text, default="", comment="备注")
