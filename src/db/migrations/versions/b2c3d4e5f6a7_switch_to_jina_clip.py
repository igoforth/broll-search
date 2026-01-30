"""switch to jina clip - rename siglip_embedding to image_embedding and change dim to 1024

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-01-23

"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop HNSW indexes
    op.execute("DROP INDEX IF EXISTS ix_scenes_siglip_embedding")
    op.execute("DROP INDEX IF EXISTS ix_scenes_caption_embedding")

    # Drop old columns
    op.drop_column("scenes", "siglip_embedding")
    op.drop_column("scenes", "caption_embedding")

    # Create new columns with 1024 dimensions (Jina CLIP v2)
    op.execute("ALTER TABLE scenes ADD COLUMN caption_embedding vector(1024)")
    op.execute("ALTER TABLE scenes ADD COLUMN image_embedding vector(1024)")

    # Recreate HNSW indexes with new column name
    op.execute("""
        CREATE INDEX ix_scenes_image_embedding
        ON scenes USING hnsw (image_embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)
    op.execute("""
        CREATE INDEX ix_scenes_caption_embedding
        ON scenes USING hnsw (caption_embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    # Reset processing status since embeddings need regeneration with new model
    op.execute(
        "UPDATE scenes SET processing_status = 'transcribed' WHERE processing_status IN ('captioned', 'complete')"
    )


def downgrade() -> None:
    # Drop HNSW indexes
    op.execute("DROP INDEX IF EXISTS ix_scenes_image_embedding")
    op.execute("DROP INDEX IF EXISTS ix_scenes_caption_embedding")

    # Drop new columns
    op.drop_column("scenes", "image_embedding")
    op.drop_column("scenes", "caption_embedding")

    # Recreate old columns with 768 dimensions (SigLIP)
    op.execute("ALTER TABLE scenes ADD COLUMN caption_embedding vector(768)")
    op.execute("ALTER TABLE scenes ADD COLUMN siglip_embedding vector(768)")

    # Recreate HNSW indexes with old column name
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
