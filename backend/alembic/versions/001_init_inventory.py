"""init: 进销存表

创建材料、供应商、批次库存、库存流水、采购单、采购明细 6 张表。
invoice 表在 Phase 2B 创建，purchase_order.invoice_id 暂不加外键约束。

Revision ID: 001_init_inventory
Revises:
Create Date: 2026-08-06 00:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '001_init_inventory'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建进销存 6 张表"""

    # 1. 材料主数据
    op.create_table('material',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='序号（自动生成）'),
        sa.Column('name', sa.String(length=200), nullable=False, comment='名称'),
        sa.Column('spec', sa.String(length=100), nullable=True, comment='规格'),
        sa.Column('industry_attr1', sa.String(length=100), nullable=True, comment='行业特征1'),
        sa.Column('industry_attr2', sa.String(length=100), nullable=True, comment='行业特征2'),
        sa.Column('category', sa.String(length=50), nullable=True, comment='分类'),
        sa.Column('unit', sa.String(length=20), nullable=False, comment='单位'),
        sa.Column('sale_price', sa.Float(), nullable=True, comment='售价'),
        sa.Column('safety_stock', sa.Integer(), nullable=True, comment='安全库存预警阈值'),
        sa.Column('remark', sa.Text(), nullable=True, comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )

    # 2. 供应商
    op.create_table('supplier',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False, comment='供应商名称'),
        sa.Column('contact', sa.String(length=100), nullable=True, comment='联系人'),
        sa.Column('phone', sa.String(length=30), nullable=True, comment='电话'),
        sa.Column('tax_no', sa.String(length=50), nullable=True, comment='税号'),
        sa.Column('remark', sa.Text(), nullable=True, comment='备注'),
        sa.PrimaryKeyConstraint('id'),
    )

    # 3. 批次库存表
    op.create_table('inventory_batch',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='关联材料'),
        sa.Column('lot_no', sa.String(length=100), nullable=False, comment='批次号'),
        sa.Column('qty', sa.Integer(), nullable=False, comment='当前批次剩余数量'),
        sa.Column('cost_price', sa.Float(), nullable=False, comment='本批次成本单价'),
        sa.Column('manufacturer', sa.String(length=200), nullable=True, comment='本批次生产厂家'),
        sa.Column('expiry_date', sa.DateTime(), nullable=True, comment='本批次保质期'),
        sa.Column('created_at', sa.DateTime(), nullable=True, comment='入库时间（FIFO 排序依据）'),
        sa.ForeignKeyConstraint(['material_id'], ['material.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_inventory_batch_material_id'), 'inventory_batch', ['material_id'], unique=False)

    # 4. 库存流水
    op.create_table('inventory_log',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='材料'),
        sa.Column('batch_id', sa.Integer(), nullable=True, comment='关联批次（可空）'),
        sa.Column('lot_no', sa.String(length=100), nullable=True, comment='批次号（冗余字段）'),
        sa.Column('change_type', sa.String(length=20), nullable=False, comment='类型：采购入库/领料出库/销售出库/盘盈/盘亏'),
        sa.Column('qty', sa.Integer(), nullable=False, comment='变动数量（正=入，负=出）'),
        sa.Column('ref_type', sa.String(length=50), nullable=True, comment='关联单据类型'),
        sa.Column('ref_id', sa.Integer(), nullable=True, comment='关联单据 ID'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['material_id'], ['material.id']),
        sa.ForeignKeyConstraint(['batch_id'], ['inventory_batch.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_inventory_log_material_id'), 'inventory_log', ['material_id'], unique=False)

    # 5. 采购单（invoice_id 暂不加外键，Phase 2B 创建 invoice 表后补充）
    op.create_table('purchase_order',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='采购单编号（自动生成）'),
        sa.Column('supplier_id', sa.Integer(), nullable=True, comment='供应商'),
        sa.Column('total_amount', sa.Float(), nullable=False, comment='总金额'),
        sa.Column('status', sa.String(length=20), nullable=False, comment='状态：待入库/已入库/待核对/已核对'),
        sa.Column('invoice_id', sa.Integer(), nullable=True, comment='关联发票（Phase 2B 后加外键）'),
        sa.Column('remark', sa.Text(), nullable=True, comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['supplier_id'], ['supplier.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )

    # 6. 采购明细
    op.create_table('purchase_item',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('purchase_order_id', sa.Integer(), nullable=False),
        sa.Column('material_id', sa.Integer(), nullable=False, comment='材料'),
        sa.Column('lot_no', sa.String(length=100), nullable=True, comment='批次号'),
        sa.Column('qty', sa.Integer(), nullable=False, comment='数量'),
        sa.Column('unit_price', sa.Float(), nullable=False, comment='单价'),
        sa.Column('amount', sa.Float(), nullable=False, comment='金额'),
        sa.ForeignKeyConstraint(['purchase_order_id'], ['purchase_order.id']),
        sa.ForeignKeyConstraint(['material_id'], ['material.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_purchase_item_purchase_order_id'), 'purchase_item', ['purchase_order_id'], unique=False)


def downgrade() -> None:
    """删除进销存 6 张表"""
    op.drop_index(op.f('ix_purchase_item_purchase_order_id'), table_name='purchase_item')
    op.drop_table('purchase_item')
    op.drop_table('purchase_order')
    op.drop_index(op.f('ix_inventory_log_material_id'), table_name='inventory_log')
    op.drop_table('inventory_log')
    op.drop_index(op.f('ix_inventory_batch_material_id'), table_name='inventory_batch')
    op.drop_table('inventory_batch')
    op.drop_table('supplier')
    op.drop_table('material')
