"""阶段 3：扫码入库、盘点调拨、库存预警与报表表结构

Revision ID: 017_add_warehouse
Revises: 016_add_procurement
Create Date: 2026-12-22
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '017_add_warehouse'
down_revision: str | Sequence[str] | None = '016_add_procurement'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建仓储与预警表，并给批次增加库位维度"""
    op.add_column('inventory_batch', sa.Column('location_id', sa.Integer(), nullable=True, comment='库位'))
    op.create_index('ix_inventory_batch_location', 'inventory_batch', ['location_id'])

    op.create_table('goods_receipt_note',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='入库单编号'),
        sa.Column('purchase_order_id', sa.Integer(), nullable=False, comment='采购订单'),
        sa.Column('supplier_id', sa.Integer(), nullable=True, comment='供应商'),
        sa.Column('warehouse_id', sa.Integer(), nullable=True, comment='仓库'),
        sa.Column('status', sa.String(length=20), default='待扫码', server_default='待扫码', nullable=False, comment='入库状态'),
        sa.Column('operator', sa.String(length=100), default='', comment='创建人'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('posted_at', sa.DateTime(), nullable=True, comment='过账时间'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['purchase_order_id'], ['purchase_order.id'], name='fk_grn_order'),
        sa.ForeignKeyConstraint(['supplier_id'], ['supplier.id'], name='fk_grn_supplier'),
        sa.ForeignKeyConstraint(['warehouse_id'], ['warehouse.id'], name='fk_grn_warehouse'),
    )
    op.create_index('ix_grn_order', 'goods_receipt_note', ['purchase_order_id'])
    op.create_index('ix_grn_status', 'goods_receipt_note', ['status'])

    op.create_table('goods_receipt_item',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('grn_id', sa.Integer(), nullable=False, comment='入库单'),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='物料'),
        sa.Column('planned_qty', sa.Integer(), nullable=False, comment='计划数量'),
        sa.Column('received_qty', sa.Integer(), default=0, server_default='0', nullable=False, comment='已扫数量'),
        sa.Column('location_id', sa.Integer(), nullable=True, comment='库位'),
        sa.Column('lot_no', sa.String(length=100), default='', comment='批次号'),
        sa.Column('unit_price', sa.Float(), default=0, nullable=False, comment='采购单价'),
        sa.Column('status', sa.String(length=20), default='待入库', server_default='待入库', nullable=False, comment='明细状态'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['grn_id'], ['goods_receipt_note.id'], name='fk_grn_item_grn'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_grn_item_material'),
        sa.ForeignKeyConstraint(['location_id'], ['location.id'], name='fk_grn_item_location'),
    )
    op.create_index('ix_grn_item_grn', 'goods_receipt_item', ['grn_id'])
    op.create_index('ix_grn_item_material', 'goods_receipt_item', ['material_id'])

    op.create_table('scan_record',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('grn_id', sa.Integer(), nullable=False, comment='入库单'),
        sa.Column('client_op_id', sa.String(length=100), nullable=False, comment='客户端操作 ID'),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='物料'),
        sa.Column('location_id', sa.Integer(), nullable=True, comment='库位'),
        sa.Column('qty', sa.Integer(), nullable=False, comment='扫码数量'),
        sa.Column('source', sa.String(length=20), default='扫码', comment='来源'),
        sa.Column('raw_payload', sa.String(length=300), default='', comment='原始扫码内容'),
        sa.Column('operator', sa.String(length=100), default='', comment='操作人'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('client_op_id'),
        sa.ForeignKeyConstraint(['grn_id'], ['goods_receipt_note.id'], name='fk_scan_record_grn'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_scan_record_material'),
        sa.ForeignKeyConstraint(['location_id'], ['location.id'], name='fk_scan_record_location'),
    )
    op.create_index('ix_scan_record_grn', 'scan_record', ['grn_id'])

    op.create_table('inbound_exception',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('grn_id', sa.Integer(), nullable=False, comment='入库单'),
        sa.Column('material_id', sa.Integer(), nullable=True, comment='物料'),
        sa.Column('exception_type', sa.String(length=20), nullable=False, comment='异常类型'),
        sa.Column('qty', sa.Integer(), default=0, comment='异常数量'),
        sa.Column('reason', sa.Text(), default='', comment='异常说明'),
        sa.Column('status', sa.String(length=20), default='待处理', server_default='待处理', nullable=False, comment='处理状态'),
        sa.Column('handled_by', sa.String(length=100), default='', comment='处理人'),
        sa.Column('handled_at', sa.DateTime(), nullable=True, comment='处理时间'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['grn_id'], ['goods_receipt_note.id'], name='fk_inbound_exception_grn'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_inbound_exception_material'),
    )
    op.create_index('ix_inbound_exception_grn', 'inbound_exception', ['grn_id'])
    op.create_index('ix_inbound_exception_status', 'inbound_exception', ['status'])

    op.create_table('stock_count',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='盘点单编号'),
        sa.Column('warehouse_id', sa.Integer(), nullable=True, comment='仓库'),
        sa.Column('status', sa.String(length=20), default='待盘点', server_default='待盘点', nullable=False, comment='盘点状态'),
        sa.Column('operator', sa.String(length=100), default='', comment='创建人'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('finished_at', sa.DateTime(), nullable=True, comment='完成时间'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['warehouse_id'], ['warehouse.id'], name='fk_stock_count_warehouse'),
    )
    op.create_index('ix_stock_count_status', 'stock_count', ['status'])

    op.create_table('stock_count_item',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('count_id', sa.Integer(), nullable=False, comment='盘点单'),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='物料'),
        sa.Column('location_id', sa.Integer(), nullable=True, comment='库位'),
        sa.Column('book_qty', sa.Integer(), default=0, nullable=False, comment='账面数量'),
        sa.Column('actual_qty', sa.Integer(), default=0, nullable=False, comment='实盘数量'),
        sa.Column('diff_qty', sa.Integer(), default=0, nullable=False, comment='差异数量'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['count_id'], ['stock_count.id'], name='fk_count_item_count'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_count_item_material'),
        sa.ForeignKeyConstraint(['location_id'], ['location.id'], name='fk_count_item_location'),
    )
    op.create_index('ix_count_item_count', 'stock_count_item', ['count_id'])

    op.create_table('stock_transfer',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='调拨单编号'),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='物料'),
        sa.Column('from_location_id', sa.Integer(), nullable=False, comment='来源库位'),
        sa.Column('to_location_id', sa.Integer(), nullable=False, comment='目标库位'),
        sa.Column('qty', sa.Integer(), nullable=False, comment='调拨数量'),
        sa.Column('operator', sa.String(length=100), default='', comment='操作人'),
        sa.Column('status', sa.String(length=20), default='已完成', server_default='已完成', nullable=False, comment='状态'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_stock_transfer_material'),
        sa.ForeignKeyConstraint(['from_location_id'], ['location.id'], name='fk_stock_transfer_from'),
        sa.ForeignKeyConstraint(['to_location_id'], ['location.id'], name='fk_stock_transfer_to'),
    )
    op.create_index('ix_stock_transfer_material', 'stock_transfer', ['material_id'])

    op.create_table('barcode_rule',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='规则编码'),
        sa.Column('prefix', sa.String(length=20), default='', comment='前缀'),
        sa.Column('length', sa.Integer(), default=8, comment='条码长度'),
        sa.Column('check_digit', sa.Integer(), default=0, comment='是否启用校验位'),
        sa.Column('enabled', sa.Integer(), default=1, comment='是否启用'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )

    op.create_table('alert_rule',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='规则编码'),
        sa.Column('rule_type', sa.String(length=20), nullable=False, comment='预警类型'),
        sa.Column('threshold', sa.Float(), default=0, comment='阈值'),
        sa.Column('days', sa.Integer(), default=0, comment='规则天数'),
        sa.Column('enabled', sa.Integer(), default=1, comment='是否启用'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )

    op.create_table('alert_event',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('rule_type', sa.String(length=20), nullable=False, comment='预警类型'),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='物料'),
        sa.Column('level', sa.String(length=20), default='普通', comment='预警级别'),
        sa.Column('message', sa.Text(), default='', comment='预警内容'),
        sa.Column('status', sa.String(length=20), default='待处理', server_default='待处理', nullable=False, comment='处理状态'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('handled_at', sa.DateTime(), nullable=True, comment='处理时间'),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id'], name='fk_alert_event_material'),
    )
    op.create_index('ix_alert_event_type', 'alert_event', ['rule_type'])
    op.create_index('ix_alert_event_status', 'alert_event', ['status'])

    op.create_table('alert_push',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('event_id', sa.Integer(), nullable=False, comment='预警事件'),
        sa.Column('channel', sa.String(length=20), default='站内', comment='推送渠道'),
        sa.Column('receiver', sa.String(length=100), default='', comment='接收人'),
        sa.Column('status', sa.String(length=20), default='已推送', comment='推送状态'),
        sa.Column('error', sa.Text(), default='', comment='失败原因'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['event_id'], ['alert_event.id'], name='fk_alert_push_event'),
    )
    op.create_index('ix_alert_push_event', 'alert_push', ['event_id'])

    op.execute(
        "INSERT OR IGNORE INTO barcode_rule (code, prefix, length, check_digit, enabled) "
        "VALUES ('DEFAULT', 'MAT', 8, 0, 1)"
    )
    op.execute(
        "INSERT OR IGNORE INTO alert_rule (code, rule_type, threshold, days, enabled) "
        "VALUES ('SAFETY', '安全库存', 0, 0, 1)"
    )
    op.execute(
        "INSERT OR IGNORE INTO alert_rule (code, rule_type, threshold, days, enabled) "
        "VALUES ('SHORTAGE', '缺料', 0, 7, 1)"
    )
    op.execute(
        "INSERT OR IGNORE INTO alert_rule (code, rule_type, threshold, days, enabled) "
        "VALUES ('SLOW', '呆滞', 0, 90, 1)"
    )


def downgrade() -> None:
    """回滚阶段 3 表结构"""
    op.drop_table('alert_push')
    op.drop_table('alert_event')
    op.drop_table('alert_rule')
    op.drop_table('barcode_rule')
    op.drop_table('stock_transfer')
    op.drop_table('stock_count_item')
    op.drop_table('stock_count')
    op.drop_table('inbound_exception')
    op.drop_table('scan_record')
    op.drop_table('goods_receipt_item')
    op.drop_table('goods_receipt_note')
    op.drop_index('ix_inventory_batch_location', table_name='inventory_batch')
    with op.batch_alter_table('inventory_batch') as batch_op:
        batch_op.drop_column('location_id')
