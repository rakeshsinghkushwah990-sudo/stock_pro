from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import DB_SCHEMA, settings

# Supabase gives a "postgresql://" URL; this selects the psycopg 3 driver.
url = make_url(settings.database_url.get_secret_value()).set(drivername="postgresql+psycopg")

# No connection is opened until the first query.
engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 10})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Parent class for all database tables."""

    metadata = MetaData(schema=DB_SCHEMA)


def get_db() -> Iterator[Session]:
    """Give a route a database session and close it afterwards."""
    with SessionLocal() as session:
        yield session
