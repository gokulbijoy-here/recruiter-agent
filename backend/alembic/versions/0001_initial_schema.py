"""initial schema with pgvector support

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-11-18 17:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy import text

# revision identifiers, used by Alembic.
revision: str = '0001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    # 1. Enable PostgreSQL extensions
    if is_postgres:
        op.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";'))
        op.execute(text('CREATE EXTENSION IF NOT EXISTS vector;'))

    # Helper types based on dialect
    uuid_type = postgresql.UUID(as_uuid=True) if is_postgres else sa.String(36)
    json_type = postgresql.JSONB if is_postgres else sa.JSON

    # 2. Create 'candidates' table
    op.create_table(
        'candidates',
        sa.Column('id', uuid_type, primary_key=True),
        sa.Column('name', sa.String(255), nullable=False, index=True),
        sa.Column('email', sa.String(255), nullable=False, unique=True, index=True),
        sa.Column('location', sa.String(255), nullable=False),
        sa.Column('current_role', sa.String(255), nullable=False),
        sa.Column('experience_years', sa.Integer(), nullable=False, index=True),
        sa.Column('education', sa.String(500), nullable=False),
        sa.Column('skills', json_type, nullable=False),
        sa.Column('resume_text', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    if is_postgres:
        op.execute(text('ALTER TABLE candidates ADD COLUMN embedding vector(384);'))
    else:
        op.add_column('candidates', sa.Column('embedding', sa.JSON(), nullable=True))

    # 3. Create 'candidate_document_chunks' table
    op.create_table(
        'candidate_document_chunks',
        sa.Column('id', uuid_type, primary_key=True),
        sa.Column('candidate_id', uuid_type, sa.ForeignKey('candidates.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('chunk_text', sa.Text(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False, index=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('candidate_id', 'chunk_index', name='unique_candidate_chunk_index')
    )
    if is_postgres:
        op.execute(text('ALTER TABLE candidate_document_chunks ADD COLUMN embedding vector(384);'))
    else:
        op.add_column('candidate_document_chunks', sa.Column('embedding', sa.JSON(), nullable=True))

    # 4. Create 'jobs' table
    op.create_table(
        'jobs',
        sa.Column('id', uuid_type, primary_key=True),
        sa.Column('title', sa.String(255), nullable=False, index=True),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('required_skills', json_type, nullable=False),
        sa.Column('preferred_skills', json_type, nullable=False),
        sa.Column('minimum_experience', sa.Integer(), nullable=False),
        sa.Column('location', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    if is_postgres:
        op.execute(text('ALTER TABLE jobs ADD COLUMN embedding vector(384);'))
    else:
        op.add_column('jobs', sa.Column('embedding', sa.JSON(), nullable=True))

    # 5. Create 'matches' table
    op.create_table(
        'matches',
        sa.Column('id', uuid_type, primary_key=True),
        sa.Column('candidate_id', uuid_type, sa.ForeignKey('candidates.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('job_id', uuid_type, sa.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('overall_score', sa.Float(), nullable=False, index=True),
        sa.Column('skill_score', sa.Float(), nullable=False),
        sa.Column('experience_score', sa.Float(), nullable=False),
        sa.Column('semantic_score', sa.Float(), nullable=False),
        sa.Column('breakdown', json_type, nullable=False),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('status', sa.String(50), nullable=False, index=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('candidate_id', 'job_id', name='unique_candidate_job_match')
    )

    # 6. Create 'agent_executions' table
    op.create_table(
        'agent_executions',
        sa.Column('id', uuid_type, primary_key=True),
        sa.Column('job_id', uuid_type, sa.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('status', sa.String(50), nullable=False, index=True),
        sa.Column('turn_count', sa.Integer(), nullable=False),
        sa.Column('total_tokens', sa.Integer(), nullable=False),
        sa.Column('tool_calls', json_type, nullable=False),
        sa.Column('execution_log', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )

    # 7. Create 'tool_logs' table
    op.create_table(
        'tool_logs',
        sa.Column('id', uuid_type, primary_key=True),
        sa.Column('execution_id', uuid_type, sa.ForeignKey('agent_executions.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('tool_name', sa.String(100), nullable=False),
        sa.Column('input_parameters', json_type, nullable=False),
        sa.Column('output_result', json_type, nullable=False),
        sa.Column('execution_time_ms', sa.Float(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    # Drop in reverse dependency order
    op.drop_table('tool_logs')
    op.drop_table('agent_executions')
    op.drop_table('matches')
    op.drop_table('jobs')
    op.drop_table('candidate_document_chunks')
    op.drop_table('candidates')
