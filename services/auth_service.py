"""Authentication and user-management business logic."""

import hashlib
import hmac
import secrets
from getpass import getpass

from repositories.user_repository import UserRepository
from models.user import User
from utils.exceptions import AuthenticationError, ValidationError, AuthorizationError
from utils.validators import required_text, valid_role
from config.settings import MIN_PASSWORD_LENGTH
from utils.logger import get_logger

logger = get_logger(__name__)


class AuthService:
    """Handles password hashing, login, account creation and permissions."""

    def __init__(self):
        self.users = UserRepository()

    @staticmethod
    def _hash_password(password, salt):
        """Hash a password with PBKDF2-HMAC-SHA256 and 310k iterations."""
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, 310_000
        ).hex()

    def has_users(self):
        """True if at least one user exists (False on a brand-new database)."""
        return self.users.count_users() > 0

    def create_user(self, username, password, role="staff"):
        """Validate input, hash the password, and store a new user."""
        username = required_text(username, "Username", 50)
        if len(password) < MIN_PASSWORD_LENGTH:
            raise ValidationError(f"Password must contain at least {MIN_PASSWORD_LENGTH} characters.")
        role = valid_role(role)

        # Generate a random per-user salt, then hash the password with it.
        salt = secrets.token_bytes(16)
        password_hash = self._hash_password(password, salt)
        try:
            user_id = self.users.create(username, password_hash, salt.hex(), role)
        except Exception as exc:
            # Translate the SQLite unique constraint into a friendly message.
            if "UNIQUE constraint failed" in str(exc):
                raise ValidationError("That username is already taken.")
            raise
        logger.info("Created user %s with role %s", username, role)
        return user_id

    def create_initial_admin(self):
        """Interactively prompt for the first administrator account."""
        while True:
            username = input("Choose admin username: ").strip()
            # getpass hides the typed password from the terminal.
            password = getpass("Choose admin password (minimum 8 characters): ")
            confirm = getpass("Confirm password: ")
            if password != confirm:
                print("Passwords do not match. Try again.")
                continue
            try:
                user_id = self.create_user(username, password, "admin")
                print(f"Administrator created (user ID: {user_id}).")
                return
            except ValidationError as exc:
                # Show the problem and loop to let the user try again.
                print(f"Error: {exc}")

    def login(self, username, password):
        """Verify credentials and return a User, or raise AuthenticationError."""
        row = self.users.find_by_username(username.strip())
        if not row:
            raise AuthenticationError("Invalid username or password.")

        # Recompute the hash with the stored salt and compare in constant time.
        salt = bytes.fromhex(row["password_salt"])
        candidate = self._hash_password(password, salt)
        if not hmac.compare_digest(candidate, row["password_hash"]):
            raise AuthenticationError("Invalid username or password.")

        logger.info("User %s logged in", row["username"])
        return User(row["id"], row["username"], row["role"])

    def reset_password(self, username, new_password):
        """Replace an active user's password after validating the new one."""
        username = required_text(username, "Username", 50)
        if len(new_password) < MIN_PASSWORD_LENGTH:
            raise ValidationError(
                f"Password must contain at least {MIN_PASSWORD_LENGTH} characters."
            )
        row = self.users.find_by_username(username)
        if not row:
            raise ValidationError("No active account with that username.")
        # Use a fresh salt, exactly like account creation.
        salt = secrets.token_bytes(16)
        password_hash = self._hash_password(new_password, salt)
        self.users.update_password(row["id"], password_hash, salt.hex())
        logger.info("Password reset for user %s", row["username"])

    def require_admin(self, user):
        """Raise AuthorizationError unless `user` is an administrator."""
        if not user or not user.is_admin:
            raise AuthorizationError("This action is available to administrators only.")

    def list_users(self, user):
        """List all users; admin-only."""
        self.require_admin(user)
        return self.users.list_users()

    def change_user_status(self, user, target_id, active):
        """Activate or deactivate a user account; admin-only."""
        self.require_admin(user)
        # Prevent an administrator from locking themselves out.
        if user.id == target_id and not active:
            raise ValidationError("You cannot deactivate your own account.")
        if not self.users.set_active(target_id, active):
            raise ValidationError("User not found.")
