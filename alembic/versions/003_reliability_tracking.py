"""Add ingestion tracking and per-message trace IDs.

Revision ID: 003_reliability_tracking
Revises: 002_vector_2048
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "003_reliability_tracking"
down_revision: str | None = "002_vector_2048"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    ingestion_status = sa.Enum(
        "Queued", "Embedding", "Indexed", "Failed", name="ingestion_status_enum"
    )
    op.create_table(
        "ingestion_tasks",
        sa.Column("task_id", sa.UUID(), primary_key=True),
        sa.Column("file_path", sa.String(512), nullable=False),
        sa.Column("status", ingestion_status, nullable=False, server_default="Queued"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_type", sa.String(255), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_ingestion_tasks_file_path", "ingestion_tasks", ["file_path"])
    op.add_column("chat_messages", sa.Column("trace_id", sa.UUID(), nullable=True))
    op.create_index("ix_chat_messages_trace_id", "chat_messages", ["trace_id"])


def downgrade() -> None:
    op.drop_index("ix_chat_messages_trace_id", table_name="chat_messages")
    op.drop_column("chat_messages", "trace_id")
    op.drop_index("ix_ingestion_tasks_file_path", table_name="ingestion_tasks")
    op.drop_table("ingestion_tasks")
    sa.Enum(name="ingestion_status_enum").drop(op.get_bind(), checkfirst=True)
