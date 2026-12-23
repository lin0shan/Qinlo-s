"""请购明细增加独立规格字段

Revision ID: 018_add_request_item_spec
Revises: 017_add_warehouse
Create Date: 2026-12-23
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '018_add_request_item_spec'
down_revision: str | Sequence[str] | None = '017_add_warehouse'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """为请购明细增加规格列，空字符串表示沿用物料主数据规格"""
    op.add_column(
        'purchase_request_item',
        sa.Column('spec', sa.String(100), nullable=False, server_default='', comment='请购规格'),
    )


def downgrade() -> None:
    """移除请购明细规格列"""
    op.drop_column('purchase_request_item', 'spec')
