"""out of stock, unconfirmed drops and failure tracking"""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("products") as batch:
        batch.add_column(sa.Column("out_of_stock", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("pending_cents", sa.BigInteger(), nullable=True))
        batch.add_column(sa.Column("fail_count", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("failure_mailed", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("products") as batch:
        for name in ("failure_mailed", "fail_count", "pending_cents", "out_of_stock"):
            batch.drop_column(name)
