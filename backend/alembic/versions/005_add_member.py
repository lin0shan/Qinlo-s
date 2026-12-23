"""add member and member_points_log tables

创建 member 表（会员）和 member_points_log 表（积分变更记录）。

Revision ID: 005_add_member
Revises: 004_add_backup
Create Date: 2026-08-06 22:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '005_add_member'
down_revision: str | Sequence[str] | None = '004_add_backup'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建 member 和 member_points_log 表"""
    op.create_table('member',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False, comment='姓名'),
        sa.Column('phone', sa.String(length=20), nullable=False, comment='手机号（唯一标识）'),
        sa.Column('gender', sa.String(length=10), default='', comment='性别'),
        sa.Column('birthday', sa.String(length=20), default='', comment='生日'),
        sa.Column('tags', sa.String(length=200), default='', comment='标签（逗号分隔）'),
        sa.Column('total_spent', sa.Float(), default=0, comment='累计消费金额'),
        sa.Column('points', sa.Integer(), default=0, comment='总积分'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('phone'),
    )

    op.create_table('member_points_log',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('member_id', sa.Integer(), nullable=False, comment='会员ID'),
        sa.Column('change_type', sa.String(length=50), nullable=False, comment='变更类型：消费/兑换/调整'),
        sa.Column('points', sa.Integer(), nullable=False, comment='积分变动（正=增加，负=减少）'),
        sa.Column('remark', sa.Text(), default='', comment='备注'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['member_id'], ['member.id'], ondelete='CASCADE'),
    )


def downgrade() -> None:
    """删除 member_points_log 和 member 表"""
    op.drop_table('member_points_log')
    op.drop_table('member')
