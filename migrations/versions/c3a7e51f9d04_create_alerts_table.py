"""create alerts table

Revision ID: c3a7e51f9d04
Revises: 8b1f3c6a2d47
Create Date: 2026-12-31 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3a7e51f9d04'
down_revision: Union[str, Sequence[str], None] = '8b1f3c6a2d47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('alerts',
    sa.Column('id', sa.Integer(), sa.Identity(always=False), nullable=False),
    sa.Column('stock_id', sa.Integer(), nullable=False),
    sa.Column('price', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('alert_type', sa.String(length=5), nullable=False),
    sa.Column('is_triggered', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('price > 0', name='alerts_price_check'),
    sa.CheckConstraint("alert_type IN ('ABOVE', 'BELOW')", name='alerts_alert_type_check'),
    sa.ForeignKeyConstraint(['stock_id'], ['stock_pro.stocks.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    schema='stock_pro'
    )
    op.create_index(op.f('ix_stock_pro_alerts_stock_id'), 'alerts', ['stock_id'], unique=False, schema='stock_pro')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_stock_pro_alerts_stock_id'), table_name='alerts', schema='stock_pro')
    op.drop_table('alerts', schema='stock_pro')
