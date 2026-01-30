"""add transcript column

Revision ID: 98fadf5db80d
Revises: 1bfd9eee5de5
Create Date: 2026-01-18 20:16:38.511900

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "98fadf5db80d"
down_revision: Union[str, None] = "1bfd9eee5de5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("scenes", sa.Column("transcript", sa.Text(), nullable=True))
    # Add full-text search index on transcript
    op.execute("""
        CREATE INDEX ix_scenes_transcript_fts
        ON scenes USING gin(to_tsvector('english', COALESCE(transcript, '')))
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_scenes_transcript_fts")
    op.drop_column("scenes", "transcript")
