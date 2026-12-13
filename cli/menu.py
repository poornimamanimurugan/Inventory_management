"""Interactive terminal menu for the Inventory Management System."""

from getpass import getpass

from utils.exceptions import InventoryError, ValidationError
from utils.logger import get_logger

logger = get_logger(__name__)


def ask_int(prompt, optional=False):
    """Prompt until an integer is entered; allow blank when optional."""
    value = input(prompt).strip()
    if optional and not value:
        return None
    try:
        return int(value)
    except ValueError:
        raise ValidationError("Please enter a whole number.")


def ask_yes_no(prompt):
    """Ask a yes/no question and return True for 'y'."""
    return input(prompt + " (y/n): ").strip().lower() == "y"


def print_table(rows, columns):
    """Print a list of dict rows as a simple aligned text table.

    `columns` is a list of (heading, key) pairs.
    """
    if not rows:
        print("No records found.")
        return
    # Compute the widest value per column (header text included).
    headings = [label for label, _ in columns]
    widths = [max(len(label), *(len(str(row.get(key, "") if row.get(key) is not None else "")) for row in rows)) for label, key in columns]
    # Print the header row and a separator line.
    print(" | ".join(label.ljust(width) for label, width in zip(headings, widths)))
    print("-+-".join("-" * width for width in widths))
    # Print each data row, padding cells to the column widths.
    for row in rows:
        print(" | ".join(str(row.get(key, "") if row.get(key) is not None else "").ljust(width)
                         for (_, key), width in zip(columns, widths)))


def login(auth):
    """Prompt for credentials until login succeeds or the user gives up."""
    while True:
        print("\nPlease log in.")
        username = input("Username: ").strip()
        password = getpass("Password: ")
        try:
            return auth.login(username, password)
        except InventoryError as exc:
            print(f"Login failed: {exc}")
            if not ask_yes_no("Try again?"):
                return None


def run_application(auth, inventory):
    """Main loop: log in, show the menu, and dispatch user choices."""
    while True:
        # Always start from a fresh login.
        user = login(auth)
        if user is None:
            print("Goodbye.")
            return
        print(f"\nWelcome, {user.username} ({user.role})")

        # Inner menu loop runs until the user logs out.
        while True:
            try:
                print("\n--- MAIN MENU ---")
                print("1. Dashboard")
                print("2. List/search products")
                print("3. Add product")
                print("4. Add category")
                print("5. Add supplier")
                print("6. List suppliers")
                print("7. Record purchase")
                print("8. Record sale")
                print("9. Adjust stock")
                print("10. Low-stock report")
                print("11. Sales history")
                print("12. Purchase history")
                print("13. Product stock history")
                # Admin-only options are hidden from staff.
                if user.is_admin:
                    print("14. Add staff/admin user")
                    print("15. List users")
                    print("16. Activate/deactivate user")
                    print("17. Update product")
                    print("18. Deactivate product")
                print("0. Logout")
                choice = input("Choose an option: ").strip()

                # Dispatch the chosen menu option to the matching action.
                if choice == "0":
                    print("Logged out.")
                    break
                elif choice == "1":
                    show_dashboard(inventory)
                elif choice == "2":
                    search = input("Search by product name or SKU (blank = all): ").strip() or None
                    print_table(inventory.list_products(search), [
                        ("ID", "id"), ("SKU", "sku"), ("Name", "name"),
                        ("Price", "unit_price"), ("Stock", "quantity"),
                        ("Reorder", "reorder_level"), ("Category", "category_name")
                    ])
                elif choice == "3":
                    add_product(inventory, user)
                elif choice == "4":
                    name = input("Category name: ")
                    description = input("Description: ")
                    print(f"Category created with ID {inventory.add_category(name, description)}")
                elif choice == "5":
                    add_supplier(inventory)
                elif choice == "6":
                    print_table(inventory.suppliers_list(), [
                        ("ID", "id"), ("Name", "name"), ("Contact", "contact_person"),
                        ("Phone", "phone"), ("Email", "email")
                    ])
                elif choice == "7":
                    record_purchase(inventory, user)
                elif choice == "8":
                    record_sale(inventory, user)
                elif choice == "9":
                    product_id = ask_int("Product ID: ")
                    change = ask_int("Quantity change (+ add / - remove): ")
                    note = input("Reason: ").strip() or "Manual adjustment"
                    inventory.adjust_stock(product_id, change, user.id, note)
                    print("Stock updated.")
                elif choice == "10":
                    print_table(inventory.low_stock_products(), [
                        ("ID", "id"), ("SKU", "sku"), ("Name", "name"),
                        ("Stock", "quantity"), ("Reorder level", "reorder_level")
                    ])
                elif choice == "11":
                    print_table(inventory.sales_history(), [
                        ("Reference", "reference"), ("Total", "total_amount"),
                        ("User", "username"), ("Date", "created_at")
                    ])
                elif choice == "12":
                    print_table(inventory.purchase_history(), [
                        ("Reference", "reference"), ("Supplier", "supplier_name"),
                        ("Total", "total_cost"), ("User", "username"), ("Date", "created_at")
                    ])
                elif choice == "13":
                    product_id = ask_int("Product ID: ")
                    print_table(inventory.stock_history(product_id), [
                        ("Date", "created_at"), ("Type", "movement_type"),
                        ("Change", "quantity_change"), ("Note", "note"), ("User", "username")
                    ])
                elif choice == "14" and user.is_admin:
                    username = input("New username: ")
                    password = getpass("Temporary password: ")
                    role = input("Role (admin/staff): ").strip().lower()
                    print(f"User created with ID {auth.create_user(username, password, role)}")
                elif choice == "15" and user.is_admin:
                    print_table(auth.list_users(user), [
                        ("ID", "id"), ("Username", "username"), ("Role", "role"),
                        ("Active", "is_active"), ("Created", "created_at")
                    ])
                elif choice == "16" and user.is_admin:
                    target_id = ask_int("User ID: ")
                    active = ask_yes_no("Activate this user?")
                    auth.change_user_status(user, target_id, active)
                    print("User status updated.")
                elif choice == "17" and user.is_admin:
                    update_product(inventory, user)
                elif choice == "18" and user.is_admin:
                    product_id = ask_int("Product ID: ")
                    if ask_yes_no("Deactivate this product?"):
                        inventory.deactivate_product(product_id, user)
                        print("Product deactivated.")
                else:
                    print("Invalid option or insufficient permissions.")
            except InventoryError as exc:
                # Expected business errors: show a clean message.
                print(f"Error: {exc}")
            except ValueError as exc:
                # Bad numeric input from the user.
                print(f"Invalid input: {exc}")
            except Exception:
                # Unexpected problems are logged and reported generically.
                logger.exception("Menu operation failed")
                print("Something went wrong. Check logs/app.log.")


def show_dashboard(inventory):
    """Print the summary numbers (products, stock, values, totals)."""
    data = inventory.summary()
    print("\n--- INVENTORY DASHBOARD ---")
    print(f"Active products : {data['product_count']}")
    print(f"Units in stock  : {data['units']}")
    print(f"Low-stock items : {data['low_stock']}")
    print(f"Stock value     : {data['stock_value']:.2f}")
    print(f"Recorded sales  : {data['sales']:.2f}")
    print(f"Recorded buys   : {data['purchases']:.2f}")


def add_product(inventory, user):
    """Prompt for product fields, then create the product."""
    sku = input("SKU: ")
    name = input("Product name: ")
    description = input("Description: ")
    price = input("Selling price: ")
    quantity = input("Opening quantity: ")
    reorder = input("Reorder level [5]: ").strip() or "5"

    # Show available categories (if any) so the user can pick an ID.
    categories = inventory.categories()
    if categories:
        print_table(categories, [("ID", "id"), ("Category", "name")])
    category_id = ask_int("Category ID (blank = none): ", optional=True)

    # Show available suppliers (if any) so the user can pick an ID.
    suppliers = inventory.suppliers_list()
    if suppliers:
        print_table(suppliers, [("ID", "id"), ("Supplier", "name")])
    supplier_id = ask_int("Supplier ID (blank = none): ", optional=True)

    product_id = inventory.add_product(
        sku, name, price, quantity, reorder, description,
        category_id, supplier_id, user.id
    )
    print(f"Product created with ID {product_id}.")


def update_product(inventory, user):
    """Let an admin edit an existing product's fields."""
    product_id = ask_int("Product ID: ")
    current = inventory.product(product_id)
    print(f"Editing {current['sku']} - {current['name']}")
    # Blank input keeps the current value (shown in brackets).
    name = input(f"Name [{current['name']}]: ").strip() or current["name"]
    price = input(f"Selling price [{current['unit_price']}]: ").strip() or current["unit_price"]
    reorder = input(f"Reorder level [{current['reorder_level']}]: ").strip() or current["reorder_level"]
    description = input("Description (blank clears it): ")
    category_id = ask_int("Category ID (blank = none): ", optional=True)
    supplier_id = ask_int("Supplier ID (blank = none): ", optional=True)
    inventory.update_product(product_id, name, price, reorder, description, category_id, supplier_id, user=user)
    print("Product updated.")


def add_supplier(inventory):
    """Prompt for supplier fields, then create the supplier."""
    name = input("Supplier name: ")
    contact = input("Contact person: ")
    phone = input("Phone: ")
    email = input("Email: ")
    address = input("Address: ")
    supplier_id = inventory.add_supplier(name, contact, phone, email, address)
    print(f"Supplier created with ID {supplier_id}.")


def transaction_lines(inventory, price_label):
    """Collect one or more (product_id, quantity) lines from the user."""
    lines = []
    while True:
        product_id = ask_int("Product ID: ")
        quantity = ask_int("Quantity: ")
        lines.append({"product_id": product_id, "quantity": quantity})
        # Keep asking until the user declines to add more items.
        if not ask_yes_no("Add another item?"):
            break
    return lines


def record_purchase(inventory, user):
    """Collect purchase lines (with unit costs) and record the purchase."""
    # Show suppliers so the user can optionally attach one.
    suppliers = inventory.suppliers_list()
    if suppliers:
        print_table(suppliers, [("ID", "id"), ("Supplier", "name")])
    supplier_id = ask_int("Supplier ID (blank = none): ", optional=True)

    lines = []
    while True:
        product_id = ask_int("Product ID: ")
        quantity = ask_int("Quantity: ")
        cost = input("Unit purchase cost: ")
        lines.append({"product_id": product_id, "quantity": quantity, "unit_cost": cost})
        if not ask_yes_no("Add another item?"):
            break

    reference, total = inventory.record_purchase(user.id, supplier_id, lines)
    print(f"Purchase {reference} saved. Total cost: {total:.2f}")


def record_sale(inventory, user):
    """Collect sale lines and record the sale using current selling prices."""
    lines = transaction_lines(inventory, "selling price")
    reference, total = inventory.record_sale(user.id, lines)
    print(f"Sale {reference} saved. Total: {total:.2f}")
