"""Database access for user accounts (CRUD on the `users` table)."""

from database.connection import get_connection


class UserRepository:
    """All SQL queries that read or write the users table."""

    def count_users(self):
        """Return how many users exist (used to detect a fresh install)."""
        with get_connection() as conn:
            return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def create(self, username, password_hash, salt, role):
        """Insert a new user and return its generated id."""
        with get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO users (username, password_hash, password_salt, role)
                   VALUES (?, ?, ?, ?)""",
                (username, password_hash, salt, role),
            )
            return cursor.lastrowid

    def find_by_username(self, username):
        """Look up an active user by username; returns a dict or None."""
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ? AND is_active = 1",
                (username,),
            ).fetchone()
            return dict(row) if row else None

    def list_users(self):
        """Return all users (without password fields) ordered by id."""
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, username, role, is_active, created_at FROM users ORDER BY id"
            ).fetchall()
            return [dict(row) for row in rows]

    def set_active(self, user_id, active):
        """Enable or disable a user account; returns number of rows changed."""
        with get_connection() as conn:
            cursor = conn.execute(
                "UPDATE users SET is_active = ? WHERE id = ?",
                (1 if active else 0, user_id),
            )
            return cursor.rowcount

    def update_password(self, user_id, password_hash, salt):
        """Replace a user's password hash and salt; returns rows changed."""
        with get_connection() as conn:
            cursor = conn.execute(
                "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
                (password_hash, salt, user_id),
            )
            return cursor.rowcount
