"""add quote and bom_template tables

创建 quote 表（报价单）和 bom_template 表（BOM物料清单模板）。

Revision ID: 006_add_quote
Revises: 005_add_member
Create Date: 2026-08-06 22:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '006_add_quote'
down_revision: str | Sequence[str] | None = '005_add_member'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建 quote 和 bom_template 表"""
    op.create_table('bom_template',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='模板编号'),
        sa.Column('name', sa.String(length=200), nullable=False, comment='模板名称'),
        sa.Column('items', sa.JSON(), nullable=False, comment='组成明细'),
        sa.Column('industry', sa.String(length=50), default='', comment='适用行业'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )

    op.create_table('quote',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='报价编号'),
        sa.Column('customer', sa.String(length=100), default='', comment='客户名称'),
        sa.Column('requirement', sa.Text(), default='', comment='需求描述'),
        sa.Column('items', sa.JSON(), nullable=False, comment='报价明细'),
        sa.Column('total_amount', sa.Float(), default=0, comment='总金额'),
        sa.Column('status', sa.String(length=20), nullable=False, default='草稿', comment='状态'),
        sa.Column('bom_template_id', sa.Integer(), nullable=True, comment='关联BOM模板ID'),
        sa.Column('work_order_id', sa.Integer(), nullable=True, comment='转化后关联工单ID'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )


def downgrade() -> None:
    """删除 quote 和 bom_template 表"""
    op.drop_table('quote')
    op.drop_table('bom_template')
