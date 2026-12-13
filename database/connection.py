"""Low-level SQLite helpers: connection factory and schema bootstrap."""

import sqlite3
from pathlib import Path
from contextlib import contextmanager

from config.settings import DATABASE_DIR, DATABASE_PATH
from utils.logger import get_logger

# Logger used to record database errors.
logger = get_logger(__name__)


@contextmanager
def get_connection():
    """
    Open a SQLite connection and always close it.
    Transactions are committed on success and rolled back on failure.

    Used as a context manager so callers get an automatic commit/rollback:
        with get_connection() as conn:
            conn.execute(...)
    """
    # Ensure the database folder exists before SQLite tries to create the file.
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    # timeout=10 waits up to 10 seconds if the database is locked by another writer.
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)

    # Return rows as dict-like objects so callers can use row["column"].
    connection.row_factory = sqlite3.Row

    # SQLite does not enforce foreign keys unless explicitly enabled per connection.
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection            # Hand the connection to the caller.
        connection.commit()         # Persist all changes if no error occurred.
    except Exception:
        connection.rollback()       # Undo partial work when something failed.
        logger.exception("Database transaction rolled back")
        raise                       # Re-raise so the caller still sees the error.
    finally:
        connection.close()          # Always free the connection.


def initialize_database():
    """Create all database tables if they do not already exist."""
    # Load the raw SQL schema file that lives next to this module.
    schema_path = Path(__file__).resolve().parent / "schema.sql"
    with open(schema_path, "r", encoding="utf-8") as schema_file:
        schema = schema_file.read()

    # Make sure the directory exists, then run the whole schema at once.
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(schema)  # Each statement uses CREATE ... IF NOT EXISTS.
        connection.commit()
        logger.info("Database initialized")
    finally:
        connection.close()
