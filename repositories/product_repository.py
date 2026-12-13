"""Database access for products, categories and stock movements."""

from database.connection import get_connection


class ProductRepository:
    """SQL operations for the product catalogue and its stock."""

    def create(self, data):
        """Insert a new product from a dict and return its id."""
        with get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO products
                   (sku, name, description, category_id, supplier_id,
                    unit_price, quantity, reorder_level)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    data["sku"], data["name"], data["description"],
                    data["category_id"], data["supplier_id"],
                    data["unit_price"], data["quantity"], data["reorder_level"],
                ),
            )
            return cursor.lastrowid

    def get(self, product_id):
        """Fetch one active product, joined with its category and supplier names."""
        with get_connection() as conn:
            row = conn.execute(
                """SELECT p.*, c.name AS category_name, s.name AS supplier_name
                   FROM products p
                   LEFT JOIN categories c ON c.id = p.category_id
                   LEFT JOIN suppliers s ON s.id = p.supplier_id
                   WHERE p.id = ? AND p.is_active = 1""",
                (product_id,),
            ).fetchone()
            return dict(row) if row else None

    def get_by_sku(self, sku):
        """Fetch an active product by its SKU, or None."""
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM products WHERE sku = ? AND is_active = 1",
                (sku,),
            ).fetchone()
            return dict(row) if row else None

    def list(self, search=None, low_stock=False):
        """List active products, optionally filtered by text search or low stock."""
        # Base query joins category/supplier so the UI can show human names.
        query = """SELECT p.*, c.name AS category_name, s.name AS supplier_name
                   FROM products p
                   LEFT JOIN categories c ON c.id = p.category_id
                   LEFT JOIN suppliers s ON s.id = p.supplier_id
                   WHERE p.is_active = 1"""
        params = []
        if search:
            # Match either the product name or the SKU.
            query += " AND (p.name LIKE ? OR p.sku LIKE ?)"
            params.extend([f"%{search}%", f"%{search}%"])
        if low_stock:
            # At or below the reorder level counts as low stock.
            query += " AND p.quantity <= p.reorder_level"
        query += " ORDER BY p.name"
        with get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(row) for row in rows]

    def update(self, product_id, data):
        """Update editable product fields; returns number of rows changed."""
        with get_connection() as conn:
            cursor = conn.execute(
                """UPDATE products
                   SET name = ?, description = ?, category_id = ?, supplier_id = ?,
                       unit_price = ?, reorder_level = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND is_active = 1""",
                (
                    data["name"], data["description"], data["category_id"],
                    data["supplier_id"], data["unit_price"], data["reorder_level"],
                    product_id,
                ),
            )
            return cursor.rowcount

    def deactivate(self, product_id):
        """Soft-delete a product by setting is_active = 0."""
        with get_connection() as conn:
            cursor = conn.execute(
                "UPDATE products SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (product_id,),
            )
            return cursor.rowcount

    def list_categories(self):
        """Return all categories ordered by name."""
        with get_connection() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT * FROM categories ORDER BY name"
            ).fetchall()]

    def add_category(self, name, description):
        """Insert a category and return its id."""
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO categories (name, description) VALUES (?, ?)",
                (name, description),
            )
            return cursor.lastrowid

    def category_exists(self, category_id):
        """True if a category with this id exists."""
        with get_connection() as conn:
            return conn.execute(
                "SELECT 1 FROM categories WHERE id = ?", (category_id,)
            ).fetchone() is not None

    def supplier_exists(self, supplier_id):
        """True if the supplier exists; None (no supplier) is always allowed."""
        if supplier_id is None:
            return True
        with get_connection() as conn:
            return conn.execute(
                "SELECT 1 FROM suppliers WHERE id = ?", (supplier_id,)
            ).fetchone() is not None

    def adjust_stock(self, product_id, change, user_id, movement_type, note):
        """Change a product's stock and record an audit movement.

        Returns False if the product does not exist. Raises ValueError if the
        change would push stock below zero. Both the quantity update and the
        movement insert run in one transaction.
        """
        with get_connection() as conn:
            row = conn.execute(
                "SELECT quantity FROM products WHERE id = ? AND is_active = 1",
                (product_id,),
            ).fetchone()
            if not row:
                return False
            new_quantity = row["quantity"] + change
            if new_quantity < 0:
                raise ValueError("Stock cannot become negative.")
            # Update the running quantity on the product.
            conn.execute(
                """UPDATE products SET quantity = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (new_quantity, product_id),
            )
            # Write the movement row for the history/audit log.
            conn.execute(
                """INSERT INTO stock_movements
                   (product_id, user_id, movement_type, quantity_change, note)
                   VALUES (?, ?, ?, ?, ?)""",
                (product_id, user_id, movement_type, change, note),
            )
            return True

    def stock_value(self):
        """Total monetary value of all active stock (quantity * unit_price)."""
        with get_connection() as conn:
            return conn.execute(
                "SELECT COALESCE(SUM(quantity * unit_price), 0) FROM products WHERE is_active = 1"
            ).fetchone()[0]
