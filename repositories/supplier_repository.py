"""Database access for suppliers (CRUD on the `suppliers` table)."""

from database.connection import get_connection


class SupplierRepository:
    """SQL operations for supplier records."""

    def create(self, data):
        """Insert a supplier from a dict and return its new id."""
        with get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO suppliers (name, contact_person, phone, email, address)
                   VALUES (?, ?, ?, ?, ?)""",
                (data["name"], data["contact_person"], data["phone"],
                 data["email"], data["address"]),
            )
            return cursor.lastrowid

    def list(self):
        """Return every supplier ordered by name."""
        with get_connection() as conn:
            rows = conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
            return [dict(row) for row in rows]

    def get(self, supplier_id):
        """Fetch a single supplier by id, or None if it does not exist."""
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
            return dict(row) if row else None

    def update(self, supplier_id, data):
        """Overwrite a supplier's fields; returns number of rows changed."""
        with get_connection() as conn:
            cursor = conn.execute(
                """UPDATE suppliers
                   SET name = ?, contact_person = ?, phone = ?, email = ?, address = ?
                   WHERE id = ?""",
                (data["name"], data["contact_person"], data["phone"],
                 data["email"], data["address"], supplier_id),
            )
            return cursor.rowcount
