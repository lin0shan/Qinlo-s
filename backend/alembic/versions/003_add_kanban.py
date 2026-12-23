"""add kanban tables

创建 work_order、task_step、task_photo 三张表。

Revision ID: 003_add_kanban
Revises: 002_add_invoice_cost
Create Date: 2026-08-06 00:02:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '003_add_kanban'
down_revision: str | Sequence[str] | None = '002_add_invoice_cost'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建任务看板 3 张表"""

    # 1. 工单
    op.create_table('work_order',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='工单编号（自动生成）'),
        sa.Column('title', sa.String(length=200), nullable=False, comment='标题'),
        sa.Column('customer', sa.String(length=100), nullable=True, comment='客户名称'),
        sa.Column('customer_phone', sa.String(length=30), nullable=True, comment='客户电话'),
        sa.Column('attachment_urls', sa.Text(), nullable=True, comment='附件URL（JSON数组字符串）'),
        sa.Column('requirement', sa.Text(), nullable=True, comment='要求描述'),
        sa.Column('quote', sa.Float(), nullable=True, comment='报价'),
        sa.Column('deadline', sa.DateTime(), nullable=True, comment='交付日期'),
        sa.Column('status', sa.String(length=20), nullable=False, comment='状态：待开工/进行中/已完工/已交付'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )

    # 2. 任务步骤
    op.create_table('task_step',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('work_order_id', sa.Integer(), nullable=False, comment='工单'),
        sa.Column('seq', sa.Integer(), nullable=False, comment='步骤顺序'),
        sa.Column('type', sa.String(length=50), nullable=True, comment='工序类型'),
        sa.Column('name', sa.String(length=200), nullable=False, comment='步骤名称'),
        sa.Column('status', sa.String(length=20), nullable=False, comment='状态：待开工/进行中/完工'),
        sa.Column('assignee', sa.String(length=100), nullable=True, comment='负责人'),
        sa.Column('start_time', sa.DateTime(), nullable=True, comment='开工时间'),
        sa.Column('end_time', sa.DateTime(), nullable=True, comment='完工时间'),
        sa.Column('labor_minutes', sa.Integer(), nullable=True, comment='工时（分钟）'),
        sa.Column('photo_count', sa.Integer(), nullable=True, comment='完工照片数'),
        sa.ForeignKeyConstraint(['work_order_id'], ['work_order.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('work_order_id', 'seq', name='uq_task_step_wo_seq'),
    )
    op.create_index(op.f('ix_task_step_work_order_id'), 'task_step', ['work_order_id'], unique=False)

    # 3. 完工照片
    op.create_table('task_photo',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('task_step_id', sa.Integer(), nullable=False, comment='步骤'),
        sa.Column('file_path', sa.String(length=500), nullable=False, comment='压缩后路径'),
        sa.Column('remark', sa.Text(), nullable=True, comment='备注'),
        sa.Column('uploaded_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['task_step_id'], ['task_step.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_task_photo_task_step_id'), 'task_photo', ['task_step_id'], unique=False)


def downgrade() -> None:
    """删除任务看板 3 张表"""
    op.drop_index(op.f('ix_task_photo_task_step_id'), table_name='task_photo')
    op.drop_table('task_photo')
    op.drop_index(op.f('ix_task_step_work_order_id'), table_name='task_step')
    op.drop_table('task_step')
    op.drop_table('work_order')
