"""Simple in-memory representation of a logged-in user."""

from dataclasses import dataclass


@dataclass
class User:
    """A user account passed around after a successful login."""

    id: int
    username: str
    role: str  # "admin" or "staff"

    @property
    def is_admin(self):
        """True when this user has administrator privileges."""
        return self.role == "admin"
