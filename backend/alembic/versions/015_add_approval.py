"""审批流：规则、实例、步骤三表

Revision ID: 015_add_approval
Revises: 014_add_organization
Create Date: 2026-12-22
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '015_add_approval'
down_revision: str | Sequence[str] | None = '014_add_organization'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建审批规则、实例、步骤表"""
    op.create_table('approval_rule',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('doc_type', sa.String(length=50), nullable=False, comment='单据类型'),
        sa.Column('step_no', sa.Integer(), nullable=False, comment='审批层级：1 部门负责人、2 总经理'),
        sa.Column('approver_source', sa.String(length=20), nullable=False, comment='审批人来源：部门负责人/总经理'),
        sa.Column('enabled', sa.Integer(), default=1, comment='是否启用'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('doc_type', 'step_no', name='uq_approval_rule_doc_step'),
    )
    op.create_index('ix_approval_rule_doc', 'approval_rule', ['doc_type'])

    op.create_table('approval_instance',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('doc_type', sa.String(length=50), nullable=False, comment='单据类型'),
        sa.Column('doc_id', sa.Integer(), nullable=False, comment='单据 ID'),
        sa.Column('status', sa.String(length=20), default='审批中', comment='审批中/通过/驳回/撤回'),
        sa.Column('current_step', sa.Integer(), default=1, comment='当前审批层级'),
        sa.Column('applicant_id', sa.Integer(), nullable=False, comment='申请人'),
        sa.Column('org_id', sa.Integer(), nullable=True, comment='发起组织'),
        sa.Column('amount', sa.Float(), nullable=False, comment='审批金额'),
        sa.Column('external_ref', sa.String(length=100), default='', comment='外部审批流水号（预留）'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('finished_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('doc_type', 'doc_id', name='uq_approval_instance_doc'),
        sa.ForeignKeyConstraint(['applicant_id'], ['user.id'], name='fk_approval_instance_applicant'),
        sa.ForeignKeyConstraint(['org_id'], ['organization.id'], name='fk_approval_instance_org'),
    )
    op.create_index('ix_approval_instance_doc', 'approval_instance', ['doc_type', 'doc_id'])
    op.create_index('ix_approval_instance_status', 'approval_instance', ['status'])

    op.create_table('approval_step',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('instance_id', sa.Integer(), nullable=False, comment='审批实例'),
        sa.Column('step_no', sa.Integer(), nullable=False, comment='层级序号'),
        sa.Column('approver_id', sa.Integer(), nullable=True, comment='实际审批人'),
        sa.Column('approver_source', sa.String(length=20), nullable=False, comment='审批来源：部门负责人/总经理'),
        sa.Column('status', sa.String(length=20), default='待审批', comment='待审批/通过/驳回/跳过'),
        sa.Column('comment', sa.Text(), default='', comment='审批意见'),
        sa.Column('acted_at', sa.DateTime(), nullable=True, comment='审批时间'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('instance_id', 'step_no', name='uq_approval_step_instance_step'),
        sa.ForeignKeyConstraint(['instance_id'], ['approval_instance.id'], name='fk_approval_step_instance'),
        sa.ForeignKeyConstraint(['approver_id'], ['user.id'], name='fk_approval_step_approver'),
    )
    op.create_index('ix_approval_step_instance', 'approval_step', ['instance_id'])


def downgrade() -> None:
    """回滚审批三表"""
    op.drop_table('approval_step')
    op.drop_table('approval_instance')
    op.drop_table('approval_rule')
