"""Command-line entry point for the Inventory Management System."""

from config.settings import APP_NAME, APP_VERSION
from database.connection import initialize_database
from utils.logger import setup_logging, get_logger
from services.auth_service import AuthService
from services.inventory_service import InventoryService
from cli.menu import run_application


def main():
    """Prepare logging/database, ensure an admin exists, then run the CLI."""
    setup_logging()
    logger = get_logger(__name__)

    try:
        # Create tables if needed and build the service objects.
        initialize_database()
        auth_service = AuthService()
        inventory_service = InventoryService()

        # Print a simple splash header.
        print("=" * 60)
        print(f"{APP_NAME} - v{APP_VERSION}")
        print("=" * 60)

        # A first-run administrator is created interactively.
        if not auth_service.has_users():
            print("\nFirst-time setup: create the initial administrator.")
            auth_service.create_initial_admin()

        # Hand control to the interactive menu loop.
        run_application(auth_service, inventory_service)
    except KeyboardInterrupt:
        # Clean shutdown when the user presses Ctrl+C.
        print("\nApplication closed.")
    except Exception:
        # Log unexpected crashes and show a friendly message.
        logger.exception("Unexpected application failure")
        print("\nAn unexpected error occurred. Check logs/app.log for details.")


if __name__ == "__main__":
    main()
