"""阶段 2：请购、计划、订单协同与统计所需表结构

Revision ID: 016_add_procurement
Revises: 015_add_approval
Create Date: 2026-12-22
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '016_add_procurement'
down_revision: str | Sequence[str] | None = '015_add_approval'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建请购、计划与订单协同表，并补充请购审批规则"""
    op.create_table('purchase_request',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='请购单编号'),
        sa.Column('title', sa.String(length=200), nullable=False, comment='请购标题'),
        sa.Column('applicant_id', sa.Integer(), nullable=False, comment='申请人'),
        sa.Column('org_id', sa.Integer(), nullable=True, comment='申请组织'),
        sa.Column('status', sa.String(length=20), default='审批中', server_default='审批中', nullable=False, comment='审批状态'),
        sa.Column('total_amount', sa.Float(), default=0, nullable=False, comment='请购金额'),
        sa.Column('needed_date', sa.DateTime(), nullable=True, comment='需求日期'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('reject_reason', sa.Text(), default='', comment='驳回原因'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['applicant_id'], ['user.id'], name='fk_purchase_request_applicant'),
        sa.ForeignKeyConstraint(['org_id'], ['organization.id'], name='fk_purchase_request_org'),
    )
    op.create_index('ix_purchase_request_applicant', 'purchase_request', ['applicant_id'])
    op.create_index('ix_purchase_request_org', 'purchase_request', ['org_id'])
    op.create_index('ix_purchase_request_status', 'purchase_request', ['status'])

    op.create_table('purchase_request_item',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('request_id', sa.Integer(), nullable=False, comment='请购单'),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='物料'),
        sa.Column('qty', sa.Integer(), nullable=False, comment='请购数量'),
        sa.Column('unit_price', sa.Float(), default=0, nullable=False, comment='参考单价'),
        sa.Column('amount', sa.Float(), default=0, nullable=False, comment='金额'),
        sa.Column('needed_date', sa.DateTime(), nullable=True, comment='明细需求日期'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['request_id'], ['purchase_request.id'], name='fk_request_item_request'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_request_item_material'),
    )
    op.create_index('ix_purchase_request_item_request', 'purchase_request_item', ['request_id'])
    op.create_index('ix_purchase_request_item_material', 'purchase_request_item', ['material_id'])

    op.create_table('purchase_plan',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='计划单编号'),
        sa.Column('supplier_id', sa.Integer(), nullable=True, comment='供应商'),
        sa.Column('status', sa.String(length=20), default='待下发', server_default='待下发', nullable=False, comment='计划状态'),
        sa.Column('total_amount', sa.Float(), default=0, nullable=False, comment='计划金额'),
        sa.Column('source_request_ids', sa.Text(), default='', comment='来源请购单 ID'),
        sa.Column('promised_date', sa.DateTime(), nullable=True, comment='计划交期'),
        sa.Column('purchase_order_id', sa.Integer(), nullable=True, comment='下发采购单'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['supplier_id'], ['supplier.id'], name='fk_purchase_plan_supplier'),
    )
    op.create_index('ix_purchase_plan_supplier', 'purchase_plan', ['supplier_id'])
    op.create_index('ix_purchase_plan_status', 'purchase_plan', ['status'])
    op.create_index('ix_purchase_plan_order', 'purchase_plan', ['purchase_order_id'])

    op.create_table('purchase_plan_item',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('plan_id', sa.Integer(), nullable=False, comment='计划单'),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='物料'),
        sa.Column('qty', sa.Integer(), nullable=False, comment='计划数量'),
        sa.Column('unit_price', sa.Float(), default=0, nullable=False, comment='参考单价'),
        sa.Column('amount', sa.Float(), default=0, nullable=False, comment='金额'),
        sa.Column('source_request_ids', sa.Text(), default='', comment='来源请购单 ID'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['plan_id'], ['purchase_plan.id'], name='fk_plan_item_plan'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_plan_item_material'),
    )
    op.create_index('ix_purchase_plan_item_plan', 'purchase_plan_item', ['plan_id'])
    op.create_index('ix_purchase_plan_item_material', 'purchase_plan_item', ['material_id'])

    op.add_column('purchase_order', sa.Column('plan_id', sa.Integer(), nullable=True, comment='来源计划单'))
    op.add_column('purchase_order', sa.Column('collab_status', sa.String(length=20), default='待下发', server_default='待下发', nullable=False, comment='协同状态'))
    op.add_column('purchase_order', sa.Column('version', sa.Integer(), default=1, server_default='1', nullable=False, comment='订单版本'))
    op.add_column('purchase_order', sa.Column('supplier_confirmed_at', sa.DateTime(), nullable=True, comment='供应商接单时间'))
    op.add_column('purchase_order', sa.Column('supplier_shipped_at', sa.DateTime(), nullable=True, comment='供应商发货时间'))
    op.add_column('purchase_order', sa.Column('label_printed_at', sa.DateTime(), nullable=True, comment='标签打印时间'))
    op.create_index('ix_purchase_order_plan_id', 'purchase_order', ['plan_id'])
    op.create_index('ix_purchase_order_collab_status', 'purchase_order', ['collab_status'])

    op.create_table('order_change_log',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False, comment='采购单'),
        sa.Column('change_type', sa.String(length=50), nullable=False, comment='变更类型'),
        sa.Column('field_name', sa.String(length=50), default='', comment='变更字段'),
        sa.Column('old_value', sa.String(length=200), default='', comment='变更前值'),
        sa.Column('new_value', sa.String(length=200), default='', comment='变更后值'),
        sa.Column('reason', sa.Text(), default='', comment='变更原因'),
        sa.Column('operator', sa.String(length=100), default='', comment='操作人'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['order_id'], ['purchase_order.id'], name='fk_order_change_log_order'),
    )
    op.create_index('ix_order_change_log_order', 'order_change_log', ['order_id'])
    op.create_index('ix_order_change_log_created', 'order_change_log', ['created_at'])

    op.create_table('order_change_request',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False, comment='采购单'),
        sa.Column('supplier_id', sa.Integer(), nullable=False, comment='提交供应商'),
        sa.Column('request_type', sa.String(length=50), nullable=False, comment='数量/交期'),
        sa.Column('material_id', sa.Integer(), nullable=True, comment='变更物料'),
        sa.Column('original_qty', sa.Integer(), nullable=True, comment='原数量'),
        sa.Column('requested_qty', sa.Integer(), nullable=True, comment='申请数量'),
        sa.Column('original_date', sa.DateTime(), nullable=True, comment='原交期'),
        sa.Column('requested_date', sa.DateTime(), nullable=True, comment='申请交期'),
        sa.Column('reason', sa.Text(), default='', comment='申请原因'),
        sa.Column('status', sa.String(length=20), default='待处理', server_default='待处理', nullable=False, comment='处理状态'),
        sa.Column('handled_by', sa.String(length=100), default='', comment='处理人'),
        sa.Column('handled_at', sa.DateTime(), nullable=True, comment='处理时间'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['order_id'], ['purchase_order.id'], name='fk_order_change_request_order'),
        sa.ForeignKeyConstraint(['supplier_id'], ['supplier.id'], name='fk_order_change_request_supplier'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_order_change_request_material'),
    )
    op.create_index('ix_order_change_request_order', 'order_change_request', ['order_id'])
    op.create_index('ix_order_change_request_status', 'order_change_request', ['status'])

    op.create_table('order_delivery',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False, comment='采购单'),
        sa.Column('delivery_no', sa.String(length=50), default='', comment='送货批次'),
        sa.Column('qty', sa.Integer(), nullable=False, comment='到货数量'),
        sa.Column('delivered_at', sa.DateTime(), nullable=True, comment='到货时间'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('operator', sa.String(length=100), default='', comment='登记人'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['order_id'], ['purchase_order.id'], name='fk_order_delivery_order'),
    )
    op.create_index('ix_order_delivery_order', 'order_delivery', ['order_id'])

    op.create_table('order_reminder',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False, comment='采购单'),
        sa.Column('method', sa.String(length=50), default='电话', comment='催货方式'),
        sa.Column('contact', sa.String(length=100), default='', comment='对接人'),
        sa.Column('content', sa.Text(), default='', comment='催货内容'),
        sa.Column('due_date', sa.DateTime(), nullable=True, comment='承诺回复日期'),
        sa.Column('status', sa.String(length=20), default='待处理', comment='处理状态'),
        sa.Column('operator', sa.String(length=100), default='', comment='操作人'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['order_id'], ['purchase_order.id'], name='fk_order_reminder_order'),
    )
    op.create_index('ix_order_reminder_order', 'order_reminder', ['order_id'])
    op.create_index('ix_order_reminder_created', 'order_reminder', ['created_at'])

    # 请购与付款共用两级审批：部门负责人 -> 总经理，不分金额档与类别；
    # 初始化脚本可能已写入，冲突时保留原值
    for doc_type in ('purchase_request', 'payment_request'):
        op.execute(
            "INSERT OR IGNORE INTO approval_rule (doc_type, step_no, approver_source, enabled) "
            f"VALUES ('{doc_type}', 1, '部门负责人', 1)"
        )
        op.execute(
            "INSERT OR IGNORE INTO approval_rule (doc_type, step_no, approver_source, enabled) "
            f"VALUES ('{doc_type}', 2, '总经理', 1)"
        )


def downgrade() -> None:
    """回滚阶段 2 表结构"""
    op.execute("DELETE FROM approval_rule WHERE doc_type IN ('purchase_request', 'payment_request')")

    op.drop_index('ix_order_reminder_created', table_name='order_reminder')
    op.drop_index('ix_order_reminder_order', table_name='order_reminder')
    op.drop_table('order_reminder')

    op.drop_index('ix_order_delivery_order', table_name='order_delivery')
    op.drop_table('order_delivery')

    op.drop_index('ix_order_change_request_status', table_name='order_change_request')
    op.drop_index('ix_order_change_request_order', table_name='order_change_request')
    op.drop_table('order_change_request')

    op.drop_index('ix_order_change_log_created', table_name='order_change_log')
    op.drop_index('ix_order_change_log_order', table_name='order_change_log')
    op.drop_table('order_change_log')

    op.drop_index('ix_purchase_order_collab_status', table_name='purchase_order')
    op.drop_index('ix_purchase_order_plan_id', table_name='purchase_order')
    with op.batch_alter_table('purchase_order') as batch_op:
        batch_op.drop_column('label_printed_at')
        batch_op.drop_column('supplier_shipped_at')
        batch_op.drop_column('supplier_confirmed_at')
        batch_op.drop_column('version')
        batch_op.drop_column('collab_status')
        batch_op.drop_column('plan_id')

    op.drop_index('ix_purchase_plan_item_material', table_name='purchase_plan_item')
    op.drop_index('ix_purchase_plan_item_plan', table_name='purchase_plan_item')
    op.drop_table('purchase_plan_item')

    op.drop_index('ix_purchase_plan_order', table_name='purchase_plan')
    op.drop_index('ix_purchase_plan_status', table_name='purchase_plan')
    op.drop_index('ix_purchase_plan_supplier', table_name='purchase_plan')
    op.drop_table('purchase_plan')

    op.drop_index('ix_purchase_request_item_material', table_name='purchase_request_item')
    op.drop_index('ix_purchase_request_item_request', table_name='purchase_request_item')
    op.drop_table('purchase_request_item')

    op.drop_index('ix_purchase_request_status', table_name='purchase_request')
    op.drop_index('ix_purchase_request_org', table_name='purchase_request')
    op.drop_index('ix_purchase_request_applicant', table_name='purchase_request')
    op.drop_table('purchase_request')
