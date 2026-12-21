This file is a merged representation of the entire codebase, combined into a single document by Repomix.

# File Summary

## Purpose
This file contains a packed representation of the entire repository's contents.
It is designed to be easily consumable by AI systems for analysis, code review,
or other automated processes.

## File Format
The content is organized as follows:
1. This summary section
2. Repository information
3. Directory structure
4. Repository files (if enabled)
5. Multiple file entries, each consisting of:
  a. A header with the file path (## File: path/to/file)
  b. The full contents of the file in a code block

## Usage Guidelines
- This file should be treated as read-only. Any changes should be made to the
  original repository files, not this packed version.
- When processing this file, use the file path to distinguish
  between different files in the repository.
- Be aware that this file may contain sensitive information. Handle it with
  the same level of security as you would the original repository.

## Notes
- Some files may have been excluded based on .gitignore rules and Repomix's configuration
- Binary files are not included in this packed representation. Please refer to the Repository Structure section for a complete list of file paths, including binary files
- Files matching patterns in .gitignore are excluded
- Files matching default ignore patterns are excluded
- Files are sorted by Git change count (files with more changes are at the bottom)

# Directory Structure
```
app/
  api/
    routes/
      mathematics.py
      progress.py
      quizzes.py
      sessions.py
      students.py
  core/
    __init__.py
    config.py
  database/
    __init__.py
    base.py
    session.py
  models/
    __init__.py
    progress.py
    quiz.py
    session.py
    student.py
  schemas/
    student.py
  services/
    math_service.py
  __init__.py
  main.py
migrations/
  versions/
    80296994e76a_create_initial_tables.py
  env.py
  README
  script.py.mako
alembic.ini
note.txt
requirements.txt
test_connection.py
```

# Files

## File: app/api/routes/mathematics.py
```python

```

## File: app/api/routes/progress.py
```python

```

## File: app/api/routes/quizzes.py
```python

```

## File: app/api/routes/sessions.py
```python

```

## File: app/api/routes/students.py
```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.session import get_db
from app.models.student import Student
from app.schemas.student import StudentCreate, StudentResponse


router = APIRouter(
    prefix="/students",
    tags=["Students"]
)


# Create a student
@router.post(
    "/",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_student(
    student_data: StudentCreate,
    db: Session = Depends(get_db)
):
    new_student = Student(
        username=student_data.username,
        email=student_data.email
    )

    db.add(new_student)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists."
        )

    db.refresh(new_student)

    return new_student


# Get all students
@router.get("/", response_model=list[StudentResponse])
def get_students(db: Session = Depends(get_db)):
    students = db.query(Student).order_by(Student.id).all()
    return students


# Get one student by ID
@router.get("/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: int,
    db: Session = Depends(get_db)
):
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if student is None:
        raise HTTPException(
            status_code=404,
            detail="Student not found."
        )

    return student
```

## File: app/core/__init__.py
```python

```

## File: app/core/config.py
```python
import os
from pathlib import Path
from dotenv import load_dotenv

# Find backend directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Load environment variables
load_dotenv(BASE_DIR / ".env")

# Get Neon connection string
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing from .env")
```

## File: app/database/__init__.py
```python

```

## File: app/database/base.py
```python
from sqlalchemy.orm import declarative_base

# All database models will inherit from Base
Base = declarative_base()
```

## File: app/database/session.py
```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import DATABASE_URL

# Connect to Neon PostgreSQL
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)

# Create database sessions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Dependency for FastAPI
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

## File: app/models/__init__.py
```python
from app.models.student import Student
from app.models.session import LearningSession
from app.models.quiz import Quiz
from app.models.progress import Progress
```

## File: app/models/progress.py
```python
from sqlalchemy import (
    Column, Integer, String, Float, ForeignKey
)
from sqlalchemy.orm import relationship

from app.database.base import Base


class Progress(Base):

    __tablename__ = "progress"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    score = Column(Float, nullable=False)

    topic = Column(String(100), nullable=False)

    mastery_level = Column(String(30), nullable=False)

    # Relationship
    student = relationship(
        "Student",
        back_populates="progress_records"
    )
```

## File: app/models/quiz.py
```python
from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship

from app.database.base import Base


class Quiz(Base):

    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)

    session_id = Column(
        Integer,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    topic = Column(
        String(100),
        nullable=False
    )

    difficulty = Column(
        String(20),
        nullable=False
    )

    # Relationship
    session = relationship(
        "LearningSession",
        back_populates="quizzes"
    )
```

## File: app/models/session.py
```python
from sqlalchemy import (
    Column, Integer, String, DateTime,
    ForeignKey, func, text
)
from sqlalchemy.orm import relationship

from app.database.base import Base


class LearningSession(Base):

    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    started_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    ended_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    status = Column(
        String(20),
        default="active",
        server_default=text("'active'"),
        nullable=False
    )

    # Relationships
    student = relationship(
        "Student",
        back_populates="sessions"
    )

    quizzes = relationship(
        "Quiz",
        back_populates="session",
        cascade="all, delete-orphan"
    )
```

## File: app/models/student.py
```python
from sqlalchemy import Column, Integer, String, DateTime, func
from sqlalchemy.orm import relationship

from app.database.base import Base


class Student(Base):

    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)

    username = Column(
        String(50),
        unique=True,
        nullable=False
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Relationships
    sessions = relationship(
        "LearningSession",
        back_populates="student",
        cascade="all, delete-orphan"
    )

    progress_records = relationship(
        "Progress",
        back_populates="student",
        cascade="all, delete-orphan"
    )
```

## File: app/schemas/student.py
```python
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class StudentCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: str = Field(min_length=5, max_length=255)


class StudentResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
```

## File: app/services/math_service.py
```python
import sympy as sp

def solve_equation(equation: str):
    x = sp.Symbol("x")

    left, right = equation.split("=")

    expr = sp.sympify(left) - sp.sympify(right)

    solutions = sp.solve(expr, x)

    return {
        "equation": equation,
        "solutions": [str(s) for s in solutions]
    }
```

## File: app/__init__.py
```python

```

## File: app/main.py
```python
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database.session import get_db
from app.api.routes.students import router as students_router


app = FastAPI(
    title="AI Adaptive Teacher API",
    description="Backend API for the AI Adaptive Teacher Avatar project",
    version="1.0.0"
)


# Allow communication with the Angular frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4200",
        "http://127.0.0.1:4200"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# Register the student routes
app.include_router(
    students_router,
    prefix="/api"
)


# Basic API test
@app.get("/health")
def health_check():
    return {"status": "API is running"}


# Database connection test through FastAPI
@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {
        "status": "Database connected successfully"
    }
```

## File: migrations/versions/80296994e76a_create_initial_tables.py
```python
"""create initial tables

Revision ID: 80296994e76a
Revises: 
Create Date: 2026-12-13 18:52:26.679960

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '80296994e76a'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.create_table('students',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('username', sa.String(length=50), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('email'),
    sa.UniqueConstraint('username')
    )
    op.create_index(op.f('ix_students_id'), 'students', ['id'], unique=False)
    op.create_table('progress',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=False),
    sa.Column('score', sa.Float(), nullable=False),
    sa.Column('topic', sa.String(length=100), nullable=False),
    sa.Column('mastery_level', sa.String(length=30), nullable=False),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_progress_id'), 'progress', ['id'], unique=False)
    op.create_index(op.f('ix_progress_student_id'), 'progress', ['student_id'], unique=False)
    op.create_table('sessions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('status', sa.String(length=20), server_default=sa.text("'active'"), nullable=False),
    sa.ForeignKeyConstraint(['student_id'], ['students.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_sessions_id'), 'sessions', ['id'], unique=False)
    op.create_index(op.f('ix_sessions_student_id'), 'sessions', ['student_id'], unique=False)
    op.create_table('quizzes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('topic', sa.String(length=100), nullable=False),
    sa.Column('difficulty', sa.String(length=20), nullable=False),
    sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_quizzes_id'), 'quizzes', ['id'], unique=False)
    op.create_index(op.f('ix_quizzes_session_id'), 'quizzes', ['session_id'], unique=False)
    # ### end Alembic commands ###


def downgrade() -> None:
    """Downgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_index(op.f('ix_quizzes_session_id'), table_name='quizzes')
    op.drop_index(op.f('ix_quizzes_id'), table_name='quizzes')
    op.drop_table('quizzes')
    op.drop_index(op.f('ix_sessions_student_id'), table_name='sessions')
    op.drop_index(op.f('ix_sessions_id'), table_name='sessions')
    op.drop_table('sessions')
    op.drop_index(op.f('ix_progress_student_id'), table_name='progress')
    op.drop_index(op.f('ix_progress_id'), table_name='progress')
    op.drop_table('progress')
    op.drop_index(op.f('ix_students_id'), table_name='students')
    op.drop_table('students')
    # ### end Alembic commands ###
```

## File: migrations/env.py
```python
from pathlib import Path
import sys

from alembic import context
from sqlalchemy import engine_from_config, pool

# Find the backend directory
BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

# Import database configuration and models
from app.core.config import DATABASE_URL
from app.database.base import Base
from app.models import Student, LearningSession, Quiz, Progress

# Alembic configuration
config = context.config

# Get database URL from .env
config.set_main_option(
    "sqlalchemy.url",
    DATABASE_URL.replace("%", "%%")
)

# Tell Alembic which models to detect
target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

## File: migrations/README
```
Generic single-database configuration.
```

## File: migrations/script.py.mako
```
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

# revision identifiers, used by Alembic.
revision: str = ${repr(up_revision)}
down_revision: Union[str, Sequence[str], None] = ${repr(down_revision)}
branch_labels: Union[str, Sequence[str], None] = ${repr(branch_labels)}
depends_on: Union[str, Sequence[str], None] = ${repr(depends_on)}


def upgrade() -> None:
    """Upgrade schema."""
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    """Downgrade schema."""
    ${downgrades if downgrades else "pass"}
```

## File: alembic.ini
```ini
[alembic]
script_location = %(here)s/migrations
prepend_sys_path = .
sqlalchemy.url =
```

## File: note.txt
```
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## File: requirements.txt
```
alembic==1.20.1
annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
click==8.5.1
fastapi==0.168.0
h11==0.16.0
idna==3.22
Mako==1.4.3
MarkupSafe==3.0.4
mpmath==1.3.0
opentelemetry-api==1.46.1
psycopg==3.3.10
psycopg-binary==3.3.10
psycopg2-binary==2.9.13
pydantic==2.14.4
pydantic_core==2.50.5
python-dotenv==1.2.4
SQLAlchemy==2.1.10
starlette==1.10.0
sympy==1.14.0
typing-inspection==0.4.5
typing_extensions==4.16.0
tzdata==2026.6
uvicorn==0.56.0
```

## File: test_connection.py
```python
from sqlalchemy import text
from app.database.session import engine

try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        print("Database connection successful!")
        print("Test result:", result.scalar())

except Exception as error:
    print("Database connection failed!")
    print(error)
```
