"""volunteer task orders (fee R0)

Revision ID: b7d1e3f5a9c2
Revises: a4f2c8e1d6b3
Create Date: 2026-11-30 15:00:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7d1e3f5a9c2"
down_revision: str | Sequence[str] | None = "a4f2c8e1d6b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """A Task Order may carry no fee: a volunteer task. Fees can still never be negative."""
    with op.batch_alter_table("task_orders", schema=None) as batch_op:
        batch_op.drop_constraint("ck_task_order_fee", type_="check")
        batch_op.create_check_constraint("ck_task_order_fee", "fee_cents >= 0")


def downgrade() -> None:
    """Fails if any volunteer Task Order exists, so no record is silently changed."""
    with op.batch_alter_table("task_orders", schema=None) as batch_op:
        batch_op.drop_constraint("ck_task_order_fee", type_="check")
        batch_op.create_check_constraint("ck_task_order_fee", "fee_cents > 0")
