"""Central configuration values used across the whole application.

Keeping paths and policy values here means every module reads the same
settings instead of hard-coding them in many places.
"""

from pathlib import Path

# Absolute path to the project root (the folder containing this package).
BASE_DIR = Path(__file__).resolve().parent.parent

# Where the SQLite database file lives.
DATABASE_DIR = BASE_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "inventory.db"

# Where application log files are written.
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "app.log"

# Names shown in the UI / splash screen.
APP_NAME = "Inventory Management System"
APP_VERSION = "1.0.0"

# Password policy: at least 8 characters.
MIN_PASSWORD_LENGTH = 8
