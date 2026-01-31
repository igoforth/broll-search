"""convert naive timestamps to timestamptz

Revision ID: d5b2e9f34c71
Revises: c4a1e8f23b60
Create Date: 2026-01-30

"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "d5b2e9f34c71"
down_revision: Union[str, None] = "c4a1e8f23b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Convert naive TIMESTAMP columns to TIMESTAMPTZ.
    # PostgreSQL interprets existing values using the session timezone,
    # which is correct here since now() stored them in server-local time.
    op.execute(
        "ALTER TABLE videos "
        "ALTER COLUMN created_at TYPE TIMESTAMPTZ USING created_at AT TIME ZONE current_setting('TIMEZONE'), "
        "ALTER COLUMN updated_at TYPE TIMESTAMPTZ USING updated_at AT TIME ZONE current_setting('TIMEZONE')"
    )
    op.execute(
        "ALTER TABLE scenes "
        "ALTER COLUMN created_at TYPE TIMESTAMPTZ USING created_at AT TIME ZONE current_setting('TIMEZONE')"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE videos "
        "ALTER COLUMN created_at TYPE TIMESTAMP, "
        "ALTER COLUMN updated_at TYPE TIMESTAMP"
    )
    op.execute("ALTER TABLE scenes ALTER COLUMN created_at TYPE TIMESTAMP")
