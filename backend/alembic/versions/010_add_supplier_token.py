"""创建供应商令牌表

用于微信令牌链接协同：一单一令牌、7 天有效、可撤销。
Revision ID: 010_add_supplier_token
Revises: 009_add_auth
Create Date: 2026-12-21
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '010_add_supplier_token'
down_revision: str | Sequence[str] | None = '009_add_auth'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建 supplier_token 表"""
    op.create_table('supplier_token',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('token', sa.String(length=64), nullable=False, comment='随机令牌'),
        sa.Column('supplier_id', sa.Integer(), nullable=False, comment='供应商 ID'),
        sa.Column('doc_type', sa.String(length=50), nullable=False, comment='单据类型'),
        sa.Column('doc_id', sa.Integer(), nullable=False, comment='单据 ID'),
        sa.Column('expires_at', sa.DateTime(), nullable=False, comment='过期时间'),
        sa.Column('revoked', sa.Integer(), default=0, comment='是否撤销：0 否 1 是'),
        sa.Column('sent_at', sa.DateTime(), nullable=True, comment='采购人员标记已发送时间'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token'),
    )
    op.create_index('ix_supplier_token_token', 'supplier_token', ['token'], unique=True)
    op.create_index('ix_supplier_token_doc', 'supplier_token', ['doc_type', 'doc_id'])


def downgrade() -> None:
    """删除 supplier_token 表"""
    op.drop_index('ix_supplier_token_doc', table_name='supplier_token')
    op.drop_index('ix_supplier_token_token', table_name='supplier_token')
    op.drop_table('supplier_token')
