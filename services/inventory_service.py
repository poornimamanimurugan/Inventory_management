"""Business rules for products, suppliers, stock, purchases and sales."""

from uuid import uuid4

from repositories.product_repository import ProductRepository
from repositories.supplier_repository import SupplierRepository
from repositories.transaction_repository import TransactionRepository
from utils.validators import (
    required_text, positive_int, non_negative_money, optional_email
)
from utils.exceptions import ValidationError, NotFoundError, AuthorizationError
from utils.logger import get_logger

logger = get_logger(__name__)


class InventoryService:
    """Business rules for products, suppliers, stock, purchases and sales."""

    def __init__(self):
        # One repository per data area; the service composes them.
        self.products = ProductRepository()
        self.suppliers = SupplierRepository()
        self.transactions = TransactionRepository()

    @staticmethod
    def _require_admin(user):
        """Raise AuthorizationError unless `user` is an acting administrator."""
        if not user or not getattr(user, "is_admin", False):
            raise AuthorizationError("This action is available to administrators only.")

    def add_category(self, name, description=""):
        """Validate and create a product category; returns its id."""
        return self.products.add_category(
            required_text(name, "Category name", 80),
            str(description).strip() or None,
        )

    def categories(self):
        """Return all categories."""
        return self.products.list_categories()

    def add_supplier(self, name, contact_person="", phone="", email="", address=""):
        """Validate supplier details and create the supplier; returns its id."""
        data = {
            "name": required_text(name, "Supplier name"),
            "contact_person": str(contact_person).strip() or None,
            "phone": str(phone).strip() or None,
            "email": optional_email(email),
            "address": str(address).strip() or None,
        }
        return self.suppliers.create(data)

    def suppliers_list(self):
        """Return all suppliers."""
        return self.suppliers.list()

    def supplier(self, supplier_id):
        """Fetch one supplier or raise NotFoundError."""
        supplier = self.suppliers.get(supplier_id)
        if not supplier:
            raise NotFoundError("Supplier not found.")
        return supplier

    def update_supplier(self, supplier_id, name, contact_person="", phone="",
                        email="", address=""):
        """Validate and overwrite an existing supplier's details."""
        self.supplier(supplier_id)  # Ensure it exists first.
        data = {
            "name": required_text(name, "Supplier name"),
            "contact_person": str(contact_person).strip() or None,
            "phone": str(phone).strip() or None,
            "email": optional_email(email),
            "address": str(address).strip() or None,
        }
        self.suppliers.update(supplier_id, data)

    def add_product(self, sku, name, unit_price, quantity=0, reorder_level=5,
                    description="", category_id=None, supplier_id=None, user_id=None):
        """Validate product input, create the product, and log opening stock."""
        # Normalise: SKU is upper-cased; text is trimmed; numbers validated.
        sku = required_text(sku, "SKU", 40).upper()
        name = required_text(name, "Product name", 120)
        price = non_negative_money(unit_price, "Unit price")
        quantity = positive_int(quantity, "Opening quantity", allow_zero=True)
        reorder_level = positive_int(reorder_level, "Reorder level", allow_zero=True)

        # Optional foreign keys must point at real records.
        if category_id is not None and not self.products.category_exists(category_id):
            raise ValidationError("Selected category does not exist.")
        if supplier_id is not None and not self.products.supplier_exists(supplier_id):
            raise ValidationError("Selected supplier does not exist.")

        data = {
            "sku": sku, "name": name, "description": str(description).strip() or None,
            "category_id": category_id, "supplier_id": supplier_id,
            "unit_price": price, "quantity": quantity, "reorder_level": reorder_level,
        }
        product_id = self.products.create(data)

        # Opening stock is recorded as a movement for traceability.
        if quantity > 0 and user_id:
            from database.connection import get_connection
            with get_connection() as conn:
                conn.execute(
                    """INSERT INTO stock_movements
                       (product_id, user_id, movement_type, quantity_change, note)
                       VALUES (?, ?, 'opening', ?, 'Opening stock')""",
                    (product_id, user_id, quantity),
                )

        logger.info("Created product SKU=%s", sku)
        return product_id

    def list_products(self, search=None, low_stock=False):
        """List active products with optional text search / low-stock filter."""
        return self.products.list(search, low_stock)

    def product(self, product_id):
        """Fetch one product or raise NotFoundError."""
        product = self.products.get(product_id)
        if not product:
            raise NotFoundError("Product not found.")
        return product

    def update_product(self, product_id, name, unit_price, reorder_level,
                       description="", category_id=None, supplier_id=None, user=None):
        """Admin-only: validate and update editable product fields."""
        self._require_admin(user)
        self.product(product_id)  # Ensure it exists first.

        if category_id is not None and not self.products.category_exists(category_id):
            raise ValidationError("Selected category does not exist.")
        if supplier_id is not None and not self.products.supplier_exists(supplier_id):
            raise ValidationError("Selected supplier does not exist.")

        data = {
            "name": required_text(name, "Product name", 120),
            "description": str(description).strip() or None,
            "category_id": category_id,
            "supplier_id": supplier_id,
            "unit_price": non_negative_money(unit_price, "Unit price"),
            "reorder_level": positive_int(reorder_level, "Reorder level", allow_zero=True),
        }
        self.products.update(product_id, data)

    def deactivate_product(self, product_id, user=None):
        """Admin-only: soft-delete (deactivate) a product."""
        self._require_admin(user)
        self.product(product_id)  # Ensure it exists first.
        self.products.deactivate(product_id)

    def adjust_stock(self, product_id, change, user_id, note="Manual adjustment"):
        """Manually add/remove stock, recording whether it was in or out."""
        self.product(product_id)  # Ensure it exists first.
        change = int(change)
        if change == 0:
            raise ValidationError("Stock adjustment cannot be zero.")
        # Positive change = stock in, negative change = stock out.
        movement = "adjustment_in" if change > 0 else "adjustment_out"
        try:
            if not self.products.adjust_stock(product_id, change, user_id, movement, note):
                raise NotFoundError("Product not found.")
        except ValueError as exc:
            # Convert repository ValueError into a domain ValidationError.
            raise ValidationError(str(exc))

    def record_purchase(self, user_id, supplier_id, lines):
        """Record a purchase (stock in); returns (reference, total)."""
        if supplier_id is not None and not self.suppliers.get(supplier_id):
            raise ValidationError("Supplier not found.")
        items = self._prepare_lines(lines, "unit_cost")
        # Unique human-readable reference, e.g. PO-1A2B3C4D5E.
        reference = "PO-" + uuid4().hex[:10].upper()
        purchase_id, total = self.transactions.create_purchase(
            supplier_id, user_id, reference, items
        )
        logger.info("Purchase %s recorded; total=%.2f", reference, total)
        return reference, total

    def record_sale(self, user_id, lines):
        """Record a sale (stock out); returns (reference, total)."""
        items = self._prepare_lines(lines, "unit_price")
        # Use the current product selling price; callers cannot set a lower price.
        for item in items:
            product = self.product(item["product_id"])
            item["unit_price"] = product["unit_price"]
        # Unique human-readable reference, e.g. SO-1A2B3C4D5E.
        reference = "SO-" + uuid4().hex[:10].upper()
        try:
            sale_id, total = self.transactions.create_sale(user_id, reference, items)
        except ValueError as exc:
            # Convert repository ValueError into a domain ValidationError.
            raise ValidationError(str(exc))
        logger.info("Sale %s recorded; total=%.2f", reference, total)
        return reference, total

    def _prepare_lines(self, lines, price_key):
        """Validate transaction lines and merge duplicates of the same product."""
        if not lines:
            raise ValidationError("At least one transaction item is required.")
        combined = {}
        for line in lines:
            product_id = positive_int(line["product_id"], "Product ID")
            quantity = positive_int(line["quantity"], "Quantity")
            product = self.product(product_id)  # Ensures the product exists.
            if product_id not in combined:
                combined[product_id] = {
                    "product_id": product_id,
                    "quantity": 0,
                    # Fall back to the product's current price when none is given.
                    price_key: non_negative_money(line.get(price_key, product["unit_price"])),
                }
            # If the same product appears twice, sum its quantities.
            combined[product_id]["quantity"] += quantity
        return list(combined.values())

    def summary(self):
        """Dashboard aggregate numbers."""
        return self.transactions.summary()

    def low_stock_products(self):
        """Products at or below their reorder level."""
        return self.products.list(low_stock=True)

    def sales_history(self):
        """Recent sales list."""
        return self.transactions.recent_sales()

    def sale_receipt(self, reference):
        """Build a plain-text receipt for a sale reference."""
        detail = self.transactions.sale_detail(reference)
        if not detail:
            raise NotFoundError("Sale not found.")
        sale = detail["sale"]
        lines = [
            "INVENTORY MANAGEMENT SYSTEM",
            "SALES RECEIPT",
            f"Reference : {sale['reference']}",
            f"Date      : {sale['created_at']}",
            f"Cashier   : {sale['username']}",
            "-" * 40,
        ]
        # One block per line item: product name then quantity x price = subtotal.
        for item in detail["items"]:
            subtotal = item["quantity"] * item["unit_price"]
            lines.append(f"{item['sku']} - {item['name']}")
            lines.append(
                f"  {item['quantity']} x {item['unit_price']:.2f} = {subtotal:.2f}"
            )
        lines.append("-" * 40)
        lines.append(f"TOTAL: {sale['total_amount']:.2f}")
        return "\n".join(lines)

    def sale_receipt_pdf(self, reference):
        """Build a PDF receipt for a sale reference (returns bytes)."""
        detail = self.transactions.sale_detail(reference)
        if not detail:
            raise NotFoundError("Sale not found.")
        try:
            # Imported lazily so the app still runs without fpdf2 installed.
            from utils.receipt_pdf import build_sale_receipt_pdf
        except ImportError as exc:
            raise ValidationError(
                "PDF bills need the 'fpdf2' package. Run: pip install -r requirements.txt"
            ) from exc
        return build_sale_receipt_pdf(detail)

    def purchase_history(self):
        """Recent purchases list."""
        return self.transactions.recent_purchases()

    def purchase_detail(self, reference):
        """Purchase header + line items, or raise NotFoundError."""
        detail = self.transactions.purchase_detail(reference)
        if not detail:
            raise NotFoundError("Purchase not found.")
        return detail

    def purchase_line_items(self):
        """Flat list of all purchase line items."""
        return self.transactions.purchase_line_items()

    def stock_history(self, product_id):
        """Stock movement history for a product (raises if it does not exist)."""
        self.product(product_id)
        return self.transactions.stock_history(product_id)
