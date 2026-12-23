"""主数据定稿：物料条码、供应商结算字段、仓库与库位

Revision ID: 012_freeze_master_data
Revises: 011_add_ai_data_chain
Create Date: 2026-12-21
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '012_freeze_master_data'
down_revision: str | Sequence[str] | None = '011_add_ai_data_chain'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """补充物料/供应商字段，创建仓库与库位表"""
    op.add_column('material', sa.Column('barcode', sa.String(length=100), nullable=True, comment='物料条码（索引，非主键）'))
    op.create_index('ix_material_barcode', 'material', ['barcode'])

    op.add_column('supplier', sa.Column('settlement_method', sa.String(length=20), default='月结', comment='结算方式（当前固定月结）'))
    op.add_column('supplier', sa.Column('payment_terms_days', sa.Integer(), default=30, comment='账期天数（开票日起算）'))
    op.add_column('supplier', sa.Column('invoice_title', sa.String(length=200), default='', comment='开票抬头'))
    op.add_column('supplier', sa.Column('invoice_tax_no', sa.String(length=50), default='', comment='开票税号'))
    op.add_column('supplier', sa.Column('bank_name', sa.String(length=100), default='', comment='开户行'))
    op.add_column('supplier', sa.Column('bank_account', sa.String(length=100), default='', comment='银行账号（脱敏显示）'))

    op.create_table('warehouse',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='仓库编码'),
        sa.Column('name', sa.String(length=100), nullable=False, comment='仓库名称'),
        sa.Column('address', sa.String(length=200), default='', comment='地址'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )

    op.create_table('location',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('warehouse_id', sa.Integer(), nullable=False, comment='所属仓库'),
        sa.Column('code', sa.String(length=50), nullable=False, comment='库位编码（如 A-01-03-02）'),
        sa.Column('capacity', sa.Integer(), default=0, comment='容量'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['warehouse_id'], ['warehouse.id']),
    )
    op.create_index('ix_location_warehouse', 'location', ['warehouse_id'])


def downgrade() -> None:
    """回滚主数据定稿"""
    op.drop_index('ix_location_warehouse', table_name='location')
    op.drop_table('location')
    op.drop_table('warehouse')
    op.drop_column('supplier', 'bank_account')
    op.drop_column('supplier', 'bank_name')
    op.drop_column('supplier', 'invoice_tax_no')
    op.drop_column('supplier', 'invoice_title')
    op.drop_column('supplier', 'payment_terms_days')
    op.drop_column('supplier', 'settlement_method')
    op.drop_index('ix_material_barcode', table_name='material')
    op.drop_column('material', 'barcode')
