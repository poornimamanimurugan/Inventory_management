"""Shared logging setup: one file log plus console output."""

import logging
from config.settings import LOG_DIR, LOG_FILE


def setup_logging():
    """Configure the root logger once at application startup."""
    # Ensure the logs directory exists before creating the file handler.
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),  # persistent log file
            logging.StreamHandler()                            # also print to console
        ],
        force=True,  # replace any handlers that were already configured
    )


def get_logger(name):
    """Return a named logger so log lines show which module produced them."""
    return logging.getLogger(name)
