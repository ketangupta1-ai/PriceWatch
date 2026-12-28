"""product description"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SAMPLES = {
    0: "Over-ear wireless headphones with active noise cancelling, soft cushioned ear cups and about 30 hours of playback on one charge. A made-up product for trying out the app.",
    1: "Compact mechanical keyboard with tactile switches, a white backlight and a detachable USB-C cable. Works wired or over Bluetooth. A made-up product for trying out the app.",
    2: "Smart watch with a bright always-on screen, heart rate and sleep tracking, GPS and water resistance for swimming. A made-up product for trying out the app.",
    3: "27-inch 4K monitor with an IPS panel, accurate colours, a height-adjustable stand and USB-C that charges a laptop. A made-up product for trying out the app.",
}


def upgrade() -> None:
    with op.batch_alter_table("products") as batch:
        batch.add_column(sa.Column("description", sa.Text(), nullable=False, server_default=""))
    # Sample products are never fetched, so give the existing ones their text here.
    for index, text in SAMPLES.items():
        op.execute(
            sa.text("UPDATE products SET description = :text WHERE is_sample AND url = :url").bindparams(
                text=text, url=f"https://example.com/sample/{index}"
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("products") as batch:
        batch.drop_column("description")
