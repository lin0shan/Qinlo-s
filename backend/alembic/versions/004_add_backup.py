"""add backup record table

创建 backup_record 表。

Revision ID: 004_add_backup
Revises: 003_add_kanban
Create Date: 2026-08-06 00:03:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '004_add_backup'
down_revision: str | Sequence[str] | None = '003_add_kanban'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建 backup_record 表"""
    op.create_table('backup_record',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('file_name', sa.String(length=500), nullable=False, comment='备份文件名'),
        sa.Column('file_size', sa.Integer(), nullable=True, comment='文件大小（字节）'),
        sa.Column('backup_type', sa.String(length=20), nullable=True, comment='类型：manual/auto/pre_restore'),
        sa.Column('encrypted', sa.Boolean(), nullable=True, comment='是否加密'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    """删除 backup_record 表"""
    op.drop_table('backup_record')
