"""change embedding dim to 768

Revision ID: 9a664fad3259
Revises: 98fadf5db80d
Create Date: 2026-01-18 20:36:58.378235

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9a664fad3259"
down_revision: Union[str, None] = "98fadf5db80d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop HNSW indexes
    op.execute("DROP INDEX IF EXISTS ix_scenes_siglip_embedding")
    op.execute("DROP INDEX IF EXISTS ix_scenes_caption_embedding")

    # Drop old columns and create new ones with 768 dimensions
    op.drop_column("scenes", "siglip_embedding")
    op.drop_column("scenes", "caption_embedding")

    op.execute("ALTER TABLE scenes ADD COLUMN caption_embedding vector(768)")
    op.execute("ALTER TABLE scenes ADD COLUMN siglip_embedding vector(768)")

    # Recreate HNSW indexes
    op.execute("""
        CREATE INDEX ix_scenes_siglip_embedding
        ON scenes USING hnsw (siglip_embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)
    op.execute("""
        CREATE INDEX ix_scenes_caption_embedding
        ON scenes USING hnsw (caption_embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    # Reset processing status since embeddings need regeneration
    op.execute(
        "UPDATE scenes SET processing_status = 'clips_extracted' WHERE processing_status = 'captioned'"
    )


def downgrade() -> None:
    # Drop HNSW indexes
    op.execute("DROP INDEX IF EXISTS ix_scenes_siglip_embedding")
    op.execute("DROP INDEX IF EXISTS ix_scenes_caption_embedding")

    # Drop columns and recreate with 1152 dimensions
    op.drop_column("scenes", "siglip_embedding")
    op.drop_column("scenes", "caption_embedding")

    op.execute("ALTER TABLE scenes ADD COLUMN caption_embedding vector(1152)")
    op.execute("ALTER TABLE scenes ADD COLUMN siglip_embedding vector(1152)")

    # Recreate HNSW indexes
    op.execute("""
        CREATE INDEX ix_scenes_siglip_embedding
        ON scenes USING hnsw (siglip_embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)
    op.execute("""
        CREATE INDEX ix_scenes_caption_embedding
        ON scenes USING hnsw (caption_embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)
