"""Tests for product, stock, purchase, sale and receipt behaviour."""

import pytest
from utils.exceptions import ValidationError, AuthorizationError


def create_product(inventory, admin_id, quantity=10):
    """Helper: create a standard test product (SKU-001 Keyboard)."""
    return inventory.add_product(
        "SKU-001", "Keyboard", 25.50, quantity, 3,
        user_id=admin_id
    )


def test_create_and_list_product(app_environment):
    """A created product can be fetched with the values that were supplied."""
    _, admin_id, _, inventory = app_environment
    product_id = create_product(inventory, admin_id)
    product = inventory.product(product_id)
    assert product["name"] == "Keyboard"
    assert product["quantity"] == 10


def test_duplicate_sku_is_rejected(app_environment):
    """Creating a second product with the same SKU fails (unique constraint)."""
    _, admin_id, _, inventory = app_environment
    create_product(inventory, admin_id)
    with pytest.raises(Exception):
        inventory.add_product("SKU-001", "Another keyboard", 10, 0)


def test_sale_reduces_stock(app_environment):
    """Recording a sale lowers stock and computes the correct total."""
    _, admin_id, _, inventory = app_environment
    product_id = create_product(inventory, admin_id)
    reference, total = inventory.record_sale(
        admin_id, [{"product_id": product_id, "quantity": 2}]
    )
    assert reference.startswith("SO-")
    assert total == 51.00
    assert inventory.product(product_id)["quantity"] == 8


def test_sale_cannot_make_stock_negative(app_environment):
    """Selling more than available is rejected and leaves stock unchanged."""
    _, admin_id, _, inventory = app_environment
    product_id = create_product(inventory, admin_id, quantity=2)
    with pytest.raises(ValidationError):
        inventory.record_sale(
            admin_id, [{"product_id": product_id, "quantity": 3}]
        )
    assert inventory.product(product_id)["quantity"] == 2


def test_purchase_increases_stock(app_environment):
    """Recording a purchase raises stock and computes the correct total."""
    _, admin_id, _, inventory = app_environment
    product_id = create_product(inventory, admin_id, quantity=2)
    _, total = inventory.record_purchase(
        admin_id, None,
        [{"product_id": product_id, "quantity": 5, "unit_cost": 12.00}]
    )
    assert total == 60.00
    assert inventory.product(product_id)["quantity"] == 7


def test_staff_cannot_update_or_deactivate_product(app_environment):
    """Staff accounts are denied product update/deactivation."""
    auth, admin_id, staff_id, inventory = app_environment
    product_id = create_product(inventory, admin_id)
    staff = auth.login("teststaff", "securepass123")
    with pytest.raises(AuthorizationError):
        inventory.update_product(product_id, "Hacked", 1, 1, user=staff)
    with pytest.raises(AuthorizationError):
        inventory.deactivate_product(product_id, user=staff)


def test_admin_can_update_product(app_environment):
    """An admin can change a product's name, price and reorder level."""
    auth, admin_id, _, inventory = app_environment
    product_id = create_product(inventory, admin_id)
    admin = auth.login("testadmin", "securepass123")
    inventory.update_product(
        product_id, "Mechanical Keyboard", 30.0, 4, user=admin
    )
    product = inventory.product(product_id)
    assert product["name"] == "Mechanical Keyboard"
    assert product["unit_price"] == 30.0
    assert product["reorder_level"] == 4


def test_supplier_can_be_updated(app_environment):
    """Suppliers can be created and then updated with new details."""
    _, admin_id, _, inventory = app_environment
    supplier_id = inventory.add_supplier("Acme")
    inventory.update_supplier(
        supplier_id, "Acme Corp", "Bob", "555-1234", "bob@acme.test", "1 Main St"
    )
    supplier = inventory.supplier(supplier_id)
    assert supplier["name"] == "Acme Corp"
    assert supplier["email"] == "bob@acme.test"


def test_sale_receipt_lists_items_and_total(app_environment):
    """The text receipt contains the reference, item name and total."""
    _, admin_id, _, inventory = app_environment
    product_id = create_product(inventory, admin_id)
    reference, _ = inventory.record_sale(
        admin_id, [{"product_id": product_id, "quantity": 2}]
    )
    receipt = inventory.sale_receipt(reference)
    assert reference in receipt
    assert "Keyboard" in receipt
    assert "TOTAL: 51.00" in receipt


def test_sale_receipt_pdf_is_generated(app_environment):
    """The PDF receipt is valid PDF bytes (starts with %PDF- and ends with EOF)."""
    _, admin_id, _, inventory = app_environment
    product_id = create_product(inventory, admin_id)
    reference, _ = inventory.record_sale(
        admin_id, [{"product_id": product_id, "quantity": 1}]
    )
    pdf = inventory.sale_receipt_pdf(reference)
    assert isinstance(pdf, bytes)
    assert pdf[:5] == b"%PDF-"
    assert b"%%EOF" in pdf[-1024:]


def test_purchase_line_items_include_item_details(app_environment):
    """The purchase line-item report exposes all expected fields."""
    _, admin_id, _, inventory = app_environment
    product_id = create_product(inventory, admin_id)
    reference, _ = inventory.record_purchase(
        admin_id, None,
        [{"product_id": product_id, "quantity": 4, "unit_cost": 12.50}],
    )
    items = inventory.purchase_line_items()
    assert len(items) == 1
    item = items[0]
    assert item["reference"] == reference
    assert item["sku"] == "SKU-001"
    assert item["product"] == "Keyboard"
    assert item["quantity"] == 4
    assert item["unit_cost"] == 12.50
    assert item["line_total"] == 50.00
