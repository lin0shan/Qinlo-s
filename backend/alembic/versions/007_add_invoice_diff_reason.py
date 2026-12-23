"""为 invoice 表添加 diff_reason 字段

Revision ID: 007_add_invoice_diff_reason
Revises: 006_add_quote
Create Date: 2026-08-09 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '007_add_invoice_diff_reason'
down_revision: str | Sequence[str] | None = '006_add_quote'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """为 invoice 表添加 diff_reason 列"""
    with op.batch_alter_table('invoice') as batch_op:
        batch_op.add_column(
            sa.Column('diff_reason', sa.Text(), nullable=True,
                      comment='差异原因（核对差异大于阈值时填写）')
        )


def downgrade() -> None:
    """移除 invoice 表的 diff_reason 列"""
    with op.batch_alter_table('invoice') as batch_op:
        batch_op.drop_column('diff_reason')
