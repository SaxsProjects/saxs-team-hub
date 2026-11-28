"""People: optional Team Hub sign-in email, separate from the contact email.

Revision ID: c5d1e7f3a9b2
Revises: b3e8f1a4d6c2
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c5d1e7f3a9b2"
down_revision: str | Sequence[str] | None = "b3e8f1a4d6c2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("people") as batch:
        batch.add_column(sa.Column("login_email", sa.String(length=320), nullable=True))
        batch.create_unique_constraint("uq_people_login_email", ["login_email"])


def downgrade() -> None:
    with op.batch_alter_table("people") as batch:
        batch.drop_constraint("uq_people_login_email", type_="unique")
        batch.drop_column("login_email")
