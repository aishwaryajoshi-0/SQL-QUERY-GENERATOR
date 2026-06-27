"""add unique query execution session

Revision ID: 2d9f0c4b8a11
Revises: cba21cfb4a2a
Create Date: 2026-06-24 17:45:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "2d9f0c4b8a11"
down_revision: Union[str, None] = "cba21cfb4a2a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM query_executions
        WHERE id IN (
            SELECT id
            FROM (
                SELECT
                    id,
                    ROW_NUMBER() OVER (
                        PARTITION BY session_id
                        ORDER BY executed_at DESC, id DESC
                    ) AS row_number
                FROM query_executions
            ) ranked
            WHERE ranked.row_number > 1
        )
        """
    )
    op.create_unique_constraint(
        "uq_query_executions_session_id",
        "query_executions",
        ["session_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_query_executions_session_id",
        "query_executions",
        type_="unique",
    )
