"""align progress and students with the P2 contract

Revision ID: b7c1d2e3f4a5
Revises: 80296994e76a
Create Date: 2026-12-19 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b7c1d2e3f4a5'
down_revision: Union[str, Sequence[str], None] = '80296994e76a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # students: external id used by P2 ("student-123")
    op.add_column('students', sa.Column('external_id', sa.String(length=64), nullable=True))
    op.create_index(op.f('ix_students_external_id'), 'students', ['external_id'], unique=True)

    # progress: new columns (server defaults keep existing rows valid)
    op.add_column('progress', sa.Column('session_ref', sa.String(length=64), nullable=True))
    op.add_column('progress', sa.Column('skill', sa.String(length=100), server_default='unknown', nullable=False))
    op.add_column('progress', sa.Column('difficulty', sa.String(length=20), server_default='beginner', nullable=False))
    op.add_column('progress', sa.Column('error_type', sa.String(length=50), nullable=True))
    op.add_column('progress', sa.Column('attempts', sa.Integer(), server_default='1', nullable=False))
    op.add_column('progress', sa.Column('next_difficulty', sa.String(length=20), nullable=True))
    op.add_column('progress', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.create_index(op.f('ix_progress_skill'), 'progress', ['skill'], unique=False)

    # score = null means "could not be evaluated"; topic is optional
    op.alter_column('progress', 'score', existing_type=sa.Float(), nullable=True)
    op.alter_column('progress', 'topic', existing_type=sa.String(length=100), nullable=True)


def downgrade() -> None:
    op.alter_column('progress', 'topic', existing_type=sa.String(length=100), nullable=False)
    op.alter_column('progress', 'score', existing_type=sa.Float(), nullable=False)

    op.drop_index(op.f('ix_progress_skill'), table_name='progress')
    op.drop_column('progress', 'created_at')
    op.drop_column('progress', 'next_difficulty')
    op.drop_column('progress', 'attempts')
    op.drop_column('progress', 'error_type')
    op.drop_column('progress', 'difficulty')
    op.drop_column('progress', 'skill')
    op.drop_column('progress', 'session_ref')

    op.drop_index(op.f('ix_students_external_id'), table_name='students')
    op.drop_column('students', 'external_id')
