"""Shared pytest fixtures.

`app_environment` points the app at a temporary database so tests never
touch the real inventory.db file.
"""

import pytest
from pathlib import Path
from config import settings
import database.connection as database_connection
from database.connection import initialize_database
from services.auth_service import AuthService
from services.inventory_service import InventoryService


@pytest.fixture
def app_environment(tmp_path, monkeypatch):
    """Create an isolated temp database with one admin and one staff user."""
    # Redirect both the config module and the already-imported connection
    # module to a throwaway database file under tmp_path.
    database_dir = tmp_path / "database"
    monkeypatch.setattr(settings, "DATABASE_DIR", database_dir)
    monkeypatch.setattr(settings, "DATABASE_PATH", database_dir / "test.db")
    monkeypatch.setattr(database_connection, "DATABASE_DIR", database_dir)
    monkeypatch.setattr(database_connection, "DATABASE_PATH", database_dir / "test.db")

    # Build the schema and seed the test accounts.
    initialize_database()
    auth = AuthService()
    admin_id = auth.create_user("testadmin", "securepass123", "admin")
    staff_id = auth.create_user("teststaff", "securepass123", "staff")
    inventory = InventoryService()
    return auth, admin_id, staff_id, inventory
