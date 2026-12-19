
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


ROOT_DIR = Path(__file__).resolve().parents[2]

load_dotenv(ROOT_DIR / ".env")


def get_engine():
    """Create a PostgreSQL database connection."""

    required_variables = [
        "DB_HOST",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
    ]

    missing = [
        variable
        for variable in required_variables
        if not os.getenv(variable)
    ]

    if missing:
        raise ValueError(
            f"Missing environment variables: {', '.join(missing)}"
        )

    host = os.getenv("DB_HOST")

    sslmode = os.getenv("DB_SSLMODE", "require")

    if sslmode not in {
        "require", "verify-ca", "verify-full", "disable"
    }:
        raise ValueError("Unsupported database SSL mode")

    if sslmode == "disable" and host not in {
        "localhost", "127.0.0.1", "::1"
    }:
        raise ValueError(
            "SSL can only be disabled for a local database"
        )

    database_url = URL.create(
        drivername="postgresql+psycopg2",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME"),
        query={"sslmode": sslmode},
    )

    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=2,
        connect_args={"connect_timeout": 15},
    )


def test_connection():
    """Verify PostgreSQL connectivity."""

    engine = get_engine()

    try:
        with engine.connect() as connection:
            database = connection.execute(
                text("SELECT current_database()")
            ).scalar()

            print("Database connection successful")
            print(f"Connected database: {database}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    test_connection()
