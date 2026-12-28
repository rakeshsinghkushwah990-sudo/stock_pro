"""link watchlist to stock id

Revision ID: 8b1f3c6a2d47
Revises: d60fc43eddb1
Create Date: 2026-12-28 20:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8b1f3c6a2d47'
down_revision: Union[str, Sequence[str], None] = 'd60fc43eddb1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = 'stock_pro'


def upgrade() -> None:
    """Upgrade schema."""
    # Existing stocks are numbered automatically.
    op.add_column('stocks', sa.Column('id', sa.Integer(), sa.Identity(), nullable=False), schema=SCHEMA)
    op.drop_constraint('stocks_pkey', 'stocks', schema=SCHEMA, type_='primary')
    op.create_primary_key('stocks_pkey', 'stocks', ['id'], schema=SCHEMA)
    op.create_unique_constraint('stocks_symbol_key', 'stocks', ['symbol'], schema=SCHEMA)

    # Keep existing watchlist rows and their dates. This stops, changing nothing,
    # if a watchlist symbol is missing from stocks.
    op.add_column('watchlist', sa.Column('stock_id', sa.Integer(), nullable=True), schema=SCHEMA)
    op.execute(
        'UPDATE stock_pro.watchlist SET stock_id = stocks.id '
        'FROM stock_pro.stocks WHERE stocks.symbol = watchlist.symbol'
    )
    op.alter_column('watchlist', 'stock_id', nullable=False, schema=SCHEMA)
    op.drop_constraint('watchlist_pkey', 'watchlist', schema=SCHEMA, type_='primary')
    op.create_primary_key('watchlist_pkey', 'watchlist', ['stock_id'], schema=SCHEMA)
    op.create_foreign_key(
        'watchlist_stock_id_fkey', 'watchlist', 'stocks', ['stock_id'], ['id'],
        source_schema=SCHEMA, referent_schema=SCHEMA, ondelete='CASCADE',
    )
    op.drop_column('watchlist', 'symbol', schema=SCHEMA)
    op.drop_column('watchlist', 'company_name', schema=SCHEMA)


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column('watchlist', sa.Column('symbol', sa.String(length=20), nullable=True), schema=SCHEMA)
    op.add_column('watchlist', sa.Column('company_name', sa.String(length=200), nullable=True), schema=SCHEMA)
    op.execute(
        'UPDATE stock_pro.watchlist SET symbol = stocks.symbol, company_name = stocks.name '
        'FROM stock_pro.stocks WHERE stocks.id = watchlist.stock_id'
    )
    op.alter_column('watchlist', 'symbol', nullable=False, schema=SCHEMA)
    op.alter_column('watchlist', 'company_name', nullable=False, schema=SCHEMA)
    op.drop_constraint('watchlist_stock_id_fkey', 'watchlist', schema=SCHEMA, type_='foreignkey')
    op.drop_constraint('watchlist_pkey', 'watchlist', schema=SCHEMA, type_='primary')
    op.create_primary_key('watchlist_pkey', 'watchlist', ['symbol'], schema=SCHEMA)
    op.drop_column('watchlist', 'stock_id', schema=SCHEMA)

    op.drop_constraint('stocks_symbol_key', 'stocks', schema=SCHEMA, type_='unique')
    op.drop_constraint('stocks_pkey', 'stocks', schema=SCHEMA, type_='primary')
    op.create_primary_key('stocks_pkey', 'stocks', ['symbol'], schema=SCHEMA)
    op.drop_column('stocks', 'id', schema=SCHEMA)
