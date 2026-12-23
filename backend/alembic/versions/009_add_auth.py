"""创建 user 表

Revision ID: 009_add_auth
Revises: 008_add_contract
Create Date: 2026-08-09 23:45:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '009_add_auth'
down_revision: str | Sequence[str] | None = '008_add_contract'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建 user 表"""
    op.create_table('user',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('username', sa.String(length=50), nullable=False, comment='用户名'),
        sa.Column('password_hash', sa.String(length=200), nullable=False, comment='密码哈希（bcrypt）'),
        sa.Column('display_name', sa.String(length=100), default='', comment='显示名称'),
        sa.Column('role', sa.String(length=20), default='查看者', comment='角色：管理员/操作员/查看者'),
        sa.Column('status', sa.String(length=10), default='启用', comment='状态：启用/禁用'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('username'),
    )


def downgrade() -> None:
    """删除 user 表"""
    op.drop_table('user')
