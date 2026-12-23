"""组织主数据：organization 表与 user/payment_request 的 org_id

Revision ID: 014_add_organization
Revises: 013_add_settlement
Create Date: 2026-12-22
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '014_add_organization'
down_revision: str | Sequence[str] | None = '013_add_settlement'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建组织表并为用户与付款申请加 org_id"""
    op.create_table('organization',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False, comment='组织编码'),
        sa.Column('name', sa.String(length=100), nullable=False, comment='组织名称'),
        sa.Column('parent_id', sa.Integer(), nullable=True, comment='上级组织，空为根'),
        sa.Column('level', sa.Integer(), default=0, comment='层级：0 总经理、1 部门'),
        sa.Column('manager_user_id', sa.Integer(), nullable=True, comment='本组织负责人'),
        sa.Column('sort_order', sa.Integer(), default=0, comment='同级排序'),
        sa.Column('status', sa.String(length=10), default='启用', comment='启用/停用'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
        sa.ForeignKeyConstraint(['parent_id'], ['organization.id'], name='fk_org_parent'),
    )
    op.create_index('ix_org_parent', 'organization', ['parent_id'])

    op.add_column('user', sa.Column('org_id', sa.Integer(), nullable=True, comment='所属组织'))
    op.create_index('ix_user_org', 'user', ['org_id'])

    op.add_column('payment_request', sa.Column('org_id', sa.Integer(), nullable=True, comment='发起组织'))
    op.create_index('ix_payment_request_org', 'payment_request', ['org_id'])


def downgrade() -> None:
    """回滚组织表与 org_id 字段"""
    op.drop_index('ix_payment_request_org', table_name='payment_request')
    op.drop_column('payment_request', 'org_id')
    op.drop_index('ix_user_org', table_name='user')
    op.drop_column('user', 'org_id')
    op.drop_index('ix_org_parent', table_name='organization')
    op.drop_table('organization')
