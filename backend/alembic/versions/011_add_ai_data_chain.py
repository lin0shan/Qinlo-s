"""AI 数据链就绪改造

新增：状态变更历史表、催办记录表；
扩展：供应商采购提前期、采购单承诺交期/实际到货日。
Revision ID: 011_add_ai_data_chain
Revises: 010_add_supplier_token
Create Date: 2026-12-21
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '011_add_ai_data_chain'
down_revision: str | Sequence[str] | None = '010_add_supplier_token'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建状态历史与催办记录表，扩展提前期字段"""
    op.create_table('entity_status_log',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=False, comment='实体类型'),
        sa.Column('entity_id', sa.Integer(), nullable=False, comment='实体 ID'),
        sa.Column('from_status', sa.String(length=50), nullable=True, comment='前状态'),
        sa.Column('to_status', sa.String(length=50), nullable=False, comment='后状态'),
        sa.Column('operator', sa.String(length=50), default='', comment='操作人'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_status_log_entity', 'entity_status_log', ['entity_type', 'entity_id'])
    op.create_index('ix_status_log_created', 'entity_status_log', ['created_at'])

    op.create_table('follow_up_record',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('doc_type', sa.String(length=50), nullable=False, comment='单据类型'),
        sa.Column('doc_id', sa.Integer(), nullable=False, comment='单据 ID'),
        sa.Column('method', sa.String(length=50), default='', comment='催办方式'),
        sa.Column('contact', sa.String(length=100), default='', comment='对接人'),
        sa.Column('reply', sa.Text(), default='', comment='供应商回复'),
        sa.Column('operator', sa.String(length=50), default='', comment='操作人'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_follow_up_doc', 'follow_up_record', ['doc_type', 'doc_id'])

    op.add_column('supplier', sa.Column('lead_days', sa.Integer(), default=0, comment='采购提前期（天）'))
    op.add_column('purchase_order', sa.Column('promised_date', sa.DateTime(), nullable=True, comment='承诺交期'))
    op.add_column('purchase_order', sa.Column('actual_date', sa.DateTime(), nullable=True, comment='实际到货日'))


def downgrade() -> None:
    """回滚数据链改造"""
    op.drop_column('purchase_order', 'actual_date')
    op.drop_column('purchase_order', 'promised_date')
    op.drop_column('supplier', 'lead_days')
    op.drop_index('ix_follow_up_doc', table_name='follow_up_record')
    op.drop_table('follow_up_record')
    op.drop_index('ix_status_log_created', table_name='entity_status_log')
    op.drop_index('ix_status_log_entity', table_name='entity_status_log')
    op.drop_table('entity_status_log')
