"""创建 contract 表

Revision ID: 008_add_contract
Revises: 007_add_invoice_diff_reason
Create Date: 2026-08-09 23:30:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '008_add_contract'
down_revision: str | Sequence[str] | None = '007_add_invoice_diff_reason'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建 contract 表"""
    op.create_table('contract',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='合同编号'),
        sa.Column('party_a', sa.String(length=200), nullable=False, comment='甲方'),
        sa.Column('party_b', sa.String(length=200), nullable=False, comment='乙方'),
        sa.Column('amount', sa.Float(), default=0, comment='合同金额'),
        sa.Column('start_date', sa.DateTime(), nullable=False, comment='开始日期'),
        sa.Column('end_date', sa.DateTime(), nullable=False, comment='结束日期'),
        sa.Column('work_order_id', sa.Integer(), nullable=True, comment='关联工单ID'),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='草稿', comment='状态：草稿/生效中/已完成/已终止'),
        sa.Column('file_path', sa.String(length=500), default='', comment='合同文件路径'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['work_order_id'], ['work_order.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )


def downgrade() -> None:
    """删除 contract 表"""
    op.drop_table('contract')
