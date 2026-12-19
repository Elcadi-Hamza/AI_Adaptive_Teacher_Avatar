"""quiz engine: questions, attempts, quiz owner

Revision ID: c3d4e5f6a7b8
Revises: b7c1d2e3f4a5
Create Date: 2026-12-19 14:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, Sequence[str], None] = 'b7c1d2e3f4a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # quizzes: owner, optional session, text session id, creation time
    op.add_column('quizzes', sa.Column('student_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_quizzes_student_id_students', 'quizzes', 'students',
        ['student_id'], ['id'], ondelete='CASCADE'
    )
    op.create_index(op.f('ix_quizzes_student_id'), 'quizzes', ['student_id'], unique=False)
    op.add_column('quizzes', sa.Column('session_ref', sa.String(length=64), nullable=True))
    op.add_column('quizzes', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.alter_column('quizzes', 'session_id', existing_type=sa.Integer(), nullable=True)

    op.create_table('quiz_questions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('quiz_id', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('equation', sa.String(length=200), nullable=False),
        sa.Column('equation_latex', sa.String(length=400), nullable=False),
        sa.Column('skill', sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(['quiz_id'], ['quizzes.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_quiz_questions_id'), 'quiz_questions', ['id'], unique=False)
    op.create_index(op.f('ix_quiz_questions_quiz_id'), 'quiz_questions', ['quiz_id'], unique=False)

    op.create_table('quiz_attempts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('question_id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=True),
        sa.Column('attempt_number', sa.Integer(), nullable=False),
        sa.Column('student_answer', sa.String(length=200), nullable=False),
        sa.Column('correct', sa.Boolean(), nullable=False),
        sa.Column('score', sa.Float(), nullable=True),
        sa.Column('error_type', sa.String(length=50), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['question_id'], ['quiz_questions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['student_id'], ['students.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_quiz_attempts_id'), 'quiz_attempts', ['id'], unique=False)
    op.create_index(op.f('ix_quiz_attempts_question_id'), 'quiz_attempts', ['question_id'], unique=False)
    op.create_index(op.f('ix_quiz_attempts_student_id'), 'quiz_attempts', ['student_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_quiz_attempts_student_id'), table_name='quiz_attempts')
    op.drop_index(op.f('ix_quiz_attempts_question_id'), table_name='quiz_attempts')
    op.drop_index(op.f('ix_quiz_attempts_id'), table_name='quiz_attempts')
    op.drop_table('quiz_attempts')

    op.drop_index(op.f('ix_quiz_questions_quiz_id'), table_name='quiz_questions')
    op.drop_index(op.f('ix_quiz_questions_id'), table_name='quiz_questions')
    op.drop_table('quiz_questions')

    op.alter_column('quizzes', 'session_id', existing_type=sa.Integer(), nullable=False)
    op.drop_column('quizzes', 'created_at')
    op.drop_column('quizzes', 'session_ref')
    op.drop_index(op.f('ix_quizzes_student_id'), table_name='quizzes')
    op.drop_constraint('fk_quizzes_student_id_students', 'quizzes', type_='foreignkey')
    op.drop_column('quizzes', 'student_id')
