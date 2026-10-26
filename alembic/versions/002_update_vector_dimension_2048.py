"""Update vector dimension to 2048 using halfvec and HNSW

Revision ID: 002_vector_2048
Revises: 001_initial_pgvector
Create Date: 2026-07-23
"""
from typing import Sequence, Union
from alembic import op

revision: str = "002_vector_2048"
down_revision: Union[str, None] = "001_initial_pgvector"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Drop existing indexes
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_ivfflat;")
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_hnsw;")

    # 2. Clear existing chunks to avoid dimension mismatch on alter
    op.execute("DELETE FROM document_chunks;")

    # 3. Alter column type to halfvec(2048)
    op.execute("ALTER TABLE document_chunks ALTER COLUMN embedding TYPE halfvec(2048);")

    # 4. Create HNSW index using halfvec_cosine_ops
    op.execute(
        "CREATE INDEX ix_document_chunks_embedding_hnsw ON document_chunks "
        "USING hnsw (embedding halfvec_cosine_ops);"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_hnsw;")
    op.execute("ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector(1024);")
    op.execute(
        "CREATE INDEX ix_document_chunks_embedding_ivfflat ON document_chunks "
        "USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);"
    )