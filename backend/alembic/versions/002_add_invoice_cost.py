"""add invoice table + purchase_order.invoice_id 外键

创建 invoice 表，并给 purchase_order.invoice_id 添加外键约束。

Revision ID: 002_add_invoice_cost
Revises: 001_init_inventory
Create Date: 2026-08-06 00:01:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '002_add_invoice_cost'
down_revision: str | Sequence[str] | None = '001_init_inventory'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建 invoice 表 + 添加 purchase_order.invoice_id 外键"""

    # 1. 创建 invoice 表
    op.create_table('invoice',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('invoice_no', sa.String(length=100), nullable=False, comment='发票号'),
        sa.Column('supplier_id', sa.Integer(), nullable=True, comment='供应商'),
        sa.Column('invoice_date', sa.DateTime(), nullable=False, comment='开票日期'),
        sa.Column('tax_amount', sa.Float(), nullable=True, comment='税额'),
        sa.Column('total_with_tax', sa.Float(), nullable=False, comment='价税合计'),
        sa.Column('status', sa.String(length=20), nullable=False, comment='状态：待核对/已核对'),
        sa.Column('remark', sa.Text(), nullable=True, comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['supplier_id'], ['supplier.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    # 2. 给 purchase_order.invoice_id 添加外键约束（SQLite 需用 batch mode）
    with op.batch_alter_table('purchase_order') as batch_op:
        batch_op.create_foreign_key(
            'fk_purchase_order_invoice_id',
            'invoice',
            ['invoice_id'],
            ['id'],
        )


def downgrade() -> None:
    """删除 invoice 表 + 移除 purchase_order.invoice_id 外键"""
    with op.batch_alter_table('purchase_order') as batch_op:
        batch_op.drop_constraint('fk_purchase_order_invoice_id', type_='foreignkey')
    op.drop_table('invoice')
