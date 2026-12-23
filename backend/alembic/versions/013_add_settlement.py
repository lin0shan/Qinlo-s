"""对账与结算：对账单、对账明细、付款申请

Revision ID: 013_add_settlement
Revises: 012_freeze_master_data
Create Date: 2026-12-22
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '013_add_settlement'
down_revision: str | Sequence[str] | None = '012_freeze_master_data'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建对账单、对账明细、付款申请表"""
    op.create_table('reconciliation_statement',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='对账单号'),
        sa.Column('supplier_id', sa.Integer(), nullable=False, comment='供应商'),
        sa.Column('period', sa.String(length=7), nullable=False, comment='对账周期 YYYY-MM'),
        sa.Column('goods_amount', sa.Float(), default=0, comment='入库金额'),
        sa.Column('adjustment_amount', sa.Float(), default=0, comment='调整金额（退货/扣款为负）'),
        sa.Column('final_amount', sa.Float(), default=0, comment='对账金额（入库+调整）'),
        sa.Column('invoice_amount', sa.Float(), default=0, comment='发票金额'),
        sa.Column('diff', sa.Float(), default=0, comment='差异（发票-对账）'),
        sa.Column('status', sa.String(length=20), default='生成', comment='状态：生成/已发送/已确认/差异处理中/已锁定/已付款'),
        sa.Column('token_sent_at', sa.DateTime(), nullable=True, comment='令牌发送时间'),
        sa.Column('confirmed_at', sa.DateTime(), nullable=True, comment='供应商确认时间'),
        sa.Column('locked_at', sa.DateTime(), nullable=True, comment='锁定时间'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['supplier_id'], ['supplier.id'], name='fk_recon_statement_supplier'),
    )
    op.create_index('ix_recon_statement_supplier', 'reconciliation_statement', ['supplier_id'])
    op.create_index('ix_recon_statement_period', 'reconciliation_statement', ['period'])
    op.create_index('ix_recon_statement_status', 'reconciliation_statement', ['status'])

    op.create_table('reconciliation_item',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('statement_id', sa.Integer(), nullable=False, comment='对账单'),
        sa.Column('source_type', sa.String(length=20), nullable=False, comment='类型：入库/退货/扣款'),
        sa.Column('source_id', sa.Integer(), nullable=True, comment='关联单据 ID'),
        sa.Column('description', sa.String(length=200), default='', comment='摘要'),
        sa.Column('amount', sa.Float(), nullable=False, comment='金额（退货/扣款为负）'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['statement_id'], ['reconciliation_statement.id'], name='fk_recon_item_statement'),
    )
    op.create_index('ix_recon_item_statement', 'reconciliation_item', ['statement_id'])

    op.create_table('payment_request',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='付款申请单号'),
        sa.Column('statement_id', sa.Integer(), nullable=False, comment='锁定对账单'),
        sa.Column('supplier_id', sa.Integer(), nullable=False, comment='供应商'),
        sa.Column('amount', sa.Float(), nullable=False, comment='申请金额'),
        sa.Column('due_date', sa.DateTime(), nullable=True, comment='应付到期日（开票日+账期）'),
        sa.Column('status', sa.String(length=20), default='待审批', comment='状态：待审批/已批准/已执行/已驳回'),
        sa.Column('applicant_id', sa.Integer(), nullable=True, comment='申请人'),
        sa.Column('approver_id', sa.Integer(), nullable=True, comment='审批人'),
        sa.Column('applied_at', sa.DateTime(), nullable=True, comment='申请时间'),
        sa.Column('approved_at', sa.DateTime(), nullable=True, comment='审批时间'),
        sa.Column('executed_at', sa.DateTime(), nullable=True, comment='付款执行时间'),
        sa.Column('payment_no', sa.String(length=100), default='', comment='付款流水号'),
        sa.Column('reject_reason', sa.Text(), default='', comment='驳回原因'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['statement_id'], ['reconciliation_statement.id'], name='fk_payment_request_statement'),
        sa.ForeignKeyConstraint(['supplier_id'], ['supplier.id'], name='fk_payment_request_supplier'),
    )
    op.create_index('ix_payment_request_statement', 'payment_request', ['statement_id'])
    op.create_index('ix_payment_request_supplier', 'payment_request', ['supplier_id'])
    op.create_index('ix_payment_request_status', 'payment_request', ['status'])


def downgrade() -> None:
    """回滚对账与结算表（SQLite 外键随表删除，无需单独 drop_constraint）"""
    op.drop_table('payment_request')
    op.drop_table('reconciliation_item')
    op.drop_table('reconciliation_statement')
