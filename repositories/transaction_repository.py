"""Database access for purchases, sales and stock history reports."""

from database.connection import get_connection


class TransactionRepository:
    """SQL operations that move stock in/out and report on transactions."""

    def create_purchase(self, supplier_id, user_id, reference, items):
        """Record a purchase and increase stock for every line.

        Each line dict needs: product_id, quantity, unit_cost.
        Returns (purchase_id, total_cost). Everything runs in one transaction:
        if any line fails, the whole purchase is rolled back.
        """
        # Total cost = sum of quantity * unit cost across all lines.
        total = sum(item["quantity"] * item["unit_cost"] for item in items)
        with get_connection() as conn:
            # Insert the purchase header row.
            cursor = conn.execute(
                "INSERT INTO purchases (supplier_id, user_id, reference, total_cost) VALUES (?, ?, ?, ?)",
                (supplier_id, user_id, reference, total),
            )
            purchase_id = cursor.lastrowid
            for item in items:
                # Insert the individual purchase line.
                conn.execute(
                    "INSERT INTO purchase_items (purchase_id, product_id, quantity, unit_cost) VALUES (?, ?, ?, ?)",
                    (purchase_id, item["product_id"], item["quantity"], item["unit_cost"]),
                )
                # Confirm the product still exists and is active.
                row = conn.execute(
                    "SELECT quantity FROM products WHERE id = ? AND is_active = 1",
                    (item["product_id"],),
                ).fetchone()
                if not row:
                    raise ValueError(f"Product {item['product_id']} does not exist.")
                # Increase stock for this product.
                conn.execute(
                    "UPDATE products SET quantity = quantity + ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (item["quantity"], item["product_id"]),
                )
                # Log the stock movement (positive quantity = stock in).
                conn.execute(
                    """INSERT INTO stock_movements
                       (product_id, user_id, movement_type, quantity_change, note)
                       VALUES (?, ?, 'purchase', ?, ?)""",
                    (item["product_id"], user_id, item["quantity"], f"Purchase {reference}"),
                )
        return purchase_id, total

    def create_sale(self, user_id, reference, items):
        """Record a sale and decrease stock for every line.

        Each line dict needs: product_id, quantity, unit_price.
        Returns (sale_id, total_amount). Raises ValueError if a product is
        missing/inactive or has insufficient stock.
        """
        # Total amount = sum of quantity * unit price across all lines.
        total = sum(item["quantity"] * item["unit_price"] for item in items)
        with get_connection() as conn:
            # Check every line before changing any stock.
            for item in items:
                row = conn.execute(
                    "SELECT quantity, is_active FROM products WHERE id = ?",
                    (item["product_id"],),
                ).fetchone()
                if not row or not row["is_active"]:
                    raise ValueError(f"Product {item['product_id']} does not exist.")
                if row["quantity"] < item["quantity"]:
                    raise ValueError(f"Insufficient stock for product ID {item['product_id']}.")
            # Insert the sale header row.
            cursor = conn.execute(
                "INSERT INTO sales (user_id, reference, total_amount) VALUES (?, ?, ?)",
                (user_id, reference, total),
            )
            sale_id = cursor.lastrowid
            for item in items:
                # Insert the individual sale line.
                conn.execute(
                    "INSERT INTO sale_items (sale_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                    (sale_id, item["product_id"], item["quantity"], item["unit_price"]),
                )
                # Decrease stock for this product.
                conn.execute(
                    "UPDATE products SET quantity = quantity - ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (item["quantity"], item["product_id"]),
                )
                # Log the stock movement (negative quantity = stock out).
                conn.execute(
                    """INSERT INTO stock_movements
                       (product_id, user_id, movement_type, quantity_change, note)
                       VALUES (?, ?, 'sale', ?, ?)""",
                    (item["product_id"], user_id, -item["quantity"], f"Sale {reference}"),
                )
        return sale_id, total

    def recent_sales(self, limit=20):
        """Return the most recent sales with the cashier's username."""
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT s.*, u.username FROM sales s
                   JOIN users u ON u.id = s.user_id
                   ORDER BY s.id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def sale_detail(self, reference):
        """Return a sale header plus its line items for a given reference."""
        with get_connection() as conn:
            sale = conn.execute(
                """SELECT s.*, u.username FROM sales s
                   JOIN users u ON u.id = s.user_id
                   WHERE s.reference = ?""",
                (reference,),
            ).fetchone()
            if not sale:
                return None
            # Line items include product SKU and name for display/receipts.
            items = conn.execute(
                """SELECT si.*, p.sku, p.name FROM sale_items si
                   JOIN products p ON p.id = si.product_id
                   WHERE si.sale_id = ? ORDER BY si.id""",
                (sale["id"],),
            ).fetchall()
            return {"sale": dict(sale), "items": [dict(row) for row in items]}

    def recent_purchases(self, limit=20):
        """Return the most recent purchases with supplier and user names."""
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT p.*, s.name AS supplier_name, u.username
                   FROM purchases p
                   LEFT JOIN suppliers s ON s.id = p.supplier_id
                   JOIN users u ON u.id = p.user_id
                   ORDER BY p.id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def purchase_detail(self, reference):
        """Return a purchase header plus its line items for a given reference."""
        with get_connection() as conn:
            purchase = conn.execute(
                """SELECT p.*, s.name AS supplier_name, u.username
                   FROM purchases p
                   LEFT JOIN suppliers s ON s.id = p.supplier_id
                   JOIN users u ON u.id = p.user_id
                   WHERE p.reference = ?""",
                (reference,),
            ).fetchone()
            if not purchase:
                return None
            # Line items include product SKU and name for reporting.
            items = conn.execute(
                """SELECT pi.*, pr.sku, pr.name FROM purchase_items pi
                   JOIN products pr ON pr.id = pi.product_id
                   WHERE pi.purchase_id = ? ORDER BY pi.id""",
                (purchase["id"],),
            ).fetchall()
            return {"purchase": dict(purchase), "items": [dict(row) for row in items]}

    def purchase_line_items(self):
        """Flat list of every purchase line item, used for reports/CSV export."""
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT p.reference, p.created_at,
                          COALESCE(s.name, 'No supplier') AS supplier,
                          u.username, pr.sku, pr.name AS product,
                          pi.quantity, pi.unit_cost,
                          (pi.quantity * pi.unit_cost) AS line_total
                   FROM purchase_items pi
                   JOIN purchases p ON p.id = pi.purchase_id
                   LEFT JOIN suppliers s ON s.id = p.supplier_id
                   JOIN users u ON u.id = p.user_id
                   JOIN products pr ON pr.id = pi.product_id
                   ORDER BY p.id DESC, pi.id"""
            ).fetchall()
            return [dict(row) for row in rows]

    def summary(self):
        """Aggregate numbers for the dashboard (counts, values, totals)."""
        with get_connection() as conn:
            # Number of active products.
            product_count = conn.execute(
                "SELECT COUNT(*) FROM products WHERE is_active = 1"
            ).fetchone()[0]
            # Total units currently in stock.
            units = conn.execute(
                "SELECT COALESCE(SUM(quantity), 0) FROM products WHERE is_active = 1"
            ).fetchone()[0]
            # Products at or below their reorder level.
            low = conn.execute(
                "SELECT COUNT(*) FROM products WHERE is_active = 1 AND quantity <= reorder_level"
            ).fetchone()[0]
            # Lifetime totals of sales and purchases.
            sales = conn.execute(
                "SELECT COALESCE(SUM(total_amount), 0) FROM sales"
            ).fetchone()[0]
            purchases = conn.execute(
                "SELECT COALESCE(SUM(total_cost), 0) FROM purchases"
            ).fetchone()[0]
            # Current monetary value of all active stock.
            stock_value = conn.execute(
                "SELECT COALESCE(SUM(quantity * unit_price), 0) FROM products WHERE is_active = 1"
            ).fetchone()[0]
            return {
                "product_count": product_count,
                "units": units,
                "low_stock": low,
                "sales": sales,
                "purchases": purchases,
                "stock_value": stock_value,
            }

    def stock_history(self, product_id):
        """Last 50 stock movements for one product, newest first."""
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT sm.*, u.username FROM stock_movements sm
                   JOIN users u ON u.id = sm.user_id
                   WHERE sm.product_id = ? ORDER BY sm.id DESC LIMIT 50""",
                (product_id,),
            ).fetchall()
            return [dict(row) for row in rows]
