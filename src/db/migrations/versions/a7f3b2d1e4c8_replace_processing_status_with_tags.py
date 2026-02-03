"""replace processing_status with processing_tags and add transcript_embedding

Revision ID: a7f3b2d1e4c8
Revises: c9a032303b01
Create Date: 2026-02-01

"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a7f3b2d1e4c8"
down_revision: Union[str, None] = "c9a032303b01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add new columns
    op.execute("ALTER TABLE scenes ADD COLUMN processing_tags text[] NOT NULL DEFAULT '{}'")
    op.execute("ALTER TABLE scenes ADD COLUMN transcript_embedding vector(1024)")

    # Migrate existing processing_status to tags
    op.execute("UPDATE scenes SET processing_tags = '{}' WHERE processing_status = 'pending'")
    op.execute(
        "UPDATE scenes SET processing_tags = '{transcript}' WHERE processing_status = 'transcribed'"
    )
    op.execute(
        "UPDATE scenes SET processing_tags = '{transcript,caption}' WHERE processing_status = 'captioned'"
    )
    op.execute(
        "UPDATE scenes SET processing_tags = '{transcript,caption,image}' WHERE processing_status = 'complete'"
    )

    # Drop old column and index
    op.execute("DROP INDEX IF EXISTS ix_scenes_processing_status")
    op.drop_column("scenes", "processing_status")

    # Add new indexes
    op.execute("CREATE INDEX ix_scenes_processing_tags ON scenes USING gin (processing_tags)")
    op.execute(
        "CREATE INDEX ix_scenes_transcript_embedding ON scenes "
        "USING hnsw (transcript_embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 64)"
    )


def downgrade() -> None:
    # Re-add processing_status column
    op.execute("ALTER TABLE scenes ADD COLUMN processing_status varchar(50) NOT NULL DEFAULT 'pending'")

    # Migrate tags back to status (best effort: pick the highest stage)
    op.execute(
        "UPDATE scenes SET processing_status = 'complete' "
        "WHERE processing_tags @> '{transcript,caption,image}'"
    )
    op.execute(
        "UPDATE scenes SET processing_status = 'captioned' "
        "WHERE processing_tags @> '{caption}' AND NOT processing_tags @> '{image}'"
    )
    op.execute(
        "UPDATE scenes SET processing_status = 'transcribed' "
        "WHERE processing_tags @> '{transcript}' AND NOT processing_tags @> '{caption}'"
    )

    # Drop new columns and indexes
    op.execute("DROP INDEX IF EXISTS ix_scenes_transcript_embedding")
    op.execute("DROP INDEX IF EXISTS ix_scenes_processing_tags")
    op.drop_column("scenes", "transcript_embedding")
    op.drop_column("scenes", "processing_tags")

    # Recreate old index
    op.execute("CREATE INDEX ix_scenes_processing_status ON scenes (processing_status)")
