# Inventory Management System
## Project Demo
Watch the demo to see the Inventory Management System
built using Python, SQLite and Streamlit.


https://github.com/user-attachments/assets/d72e642b-26c4-4204-9a54-3d208bac00d7



A beginner-friendly inventory management application built with Python 3 and SQLite, with both a command-line interface (CLI) and a Streamlit browser dashboard.

## Features

- Admin and staff authentication with salted PBKDF2-HMAC-SHA256 password hashing.
- Role-based access control for user administration and product maintenance.
- Product catalogue with unique SKU, category, supplier, selling price, quantity and reorder level.
- Supplier and category management.
- Purchase recording that increases stock.
- Sales recording that decreases stock and prevents overselling.
- Stock adjustment and movement history.
- Low-stock report and inventory dashboard.
- Streamlit web dashboard with KPI cards, category stock chart, product search, low-stock alerts, sales/purchase history, and admin-only user management.
- SQLite foreign keys, constraints, parameterized SQL, transaction commit/rollback.
- Application logging and automated tests.

## Requirements

- Python 3.10+
- pip
- pytest (development/testing dependency)

The application uses Python standard-library modules at runtime. SQLite is included with standard Python installations.

## Setup

```bash
git clone <YOUR_REPOSITORY_URL>
cd inventory_management_system
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 main.py
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

On first run, the program asks you to create the initial administrator. Use a unique username and a strong password of at least eight characters. The password is never stored as plain text.

## Run tests

```bash
python3 -m pytest -v
```

Tests use a temporary SQLite database and do not modify the real application database.

## Run the command-line application

```bash
python3 main.py
```

## Run the Streamlit web dashboard

Start the browser dashboard from the project root: 

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run streamlit_app.py
```

Streamlit will print a local URL (usually `http://localhost:8501`). Open it in your browser. Both the CLI and Streamlit app use the same `database/inventory.db` file, so inventory changes made through either interface are visible to the other. On a brand-new database, the dashboard guides you through creating the first administrator. Existing CLI accounts can sign in to Streamlit with the same username and password. The dashboard can add products, record purchases and sales, adjust stock, view stock movements, manage suppliers, download printable PDF bills for sales, and (for administrators) manage user accounts.


Log in with the administrator account created on first run. Admins can create staff accounts from the menu. Staff can perform normal inventory operations but cannot administer users or deactivate/update products.

## Architecture

The project uses a layered architecture:

1. `cli/` — terminal prompts and display.
2. `streamlit_app.py` — browser dashboard and dashboard navigation.
2. `services/` — business rules, validation and authorization.
3. `repositories/` — SQL queries and persistence operations.
4. `database/` — connection lifecycle and schema.
5. `models/` — simple data objects.
6. `utils/` — validation, application exceptions and logging.
7. `config/` — centralized paths and settings.
8. `tests/` — automated tests.

Typical request flow:

`CLI -> Service -> Repository -> SQLite`

The service layer does not ask the CLI to execute SQL. Repository methods use parameterized SQL placeholders (`?`) to avoid SQL injection.

## Database schema

- `users`: usernames, password hash/salt, role and active status.
- `categories`: unique category names.
- `suppliers`: supplier contact information.
- `products`: unique SKU, category/supplier references, price, on-hand quantity and reorder level.
- `purchases`: purchase header, supplier, creator and total.
- `purchase_items`: products and quantities/costs belonging to a purchase.
- `sales`: sale header, creator and total.
- `sale_items`: products and quantities/prices belonging to a sale.
- `stock_movements`: auditable record of opening stock, purchases, sales and manual adjustments.

Relationships:
- A category can have many products.
- A supplier can be associated with many products and purchases.
- A purchase has many purchase items.
- A sale has many sale items.
- A product has many stock movements.
- A user can create many purchases, sales and stock movements.

The full executable SQL schema is in `database/schema.sql`.

## Security and reliability notes

- Passwords are hashed with PBKDF2-HMAC-SHA256 and a random per-user salt.
- Password comparisons use `hmac.compare_digest`.
- SQL statements use bound parameters.
- Foreign-key enforcement is enabled on every application connection.
- Purchase and sale writes run in a single transaction. An exception rolls back the entire operation.
- Database constraints prevent negative product quantities and invalid transaction quantities.
- Admin-only operations are checked in the service layer, not merely hidden in the menu.
- Logs are written to `logs/app.log`. Do not commit local database or log files.

## Important scope notes

This is a portfolio/learning application, not a certified accounting or production ERP system. Monetary values are represented as SQLite REAL for simplicity; a production financial system should use integer minor units (for example, cents) or a carefully designed decimal strategy. Add audit policies, backups, migrations, stronger operational controls and deployment hardening before real business use.

## Suggested interview discussion

Be ready to explain:
- Why the application is split into CLI, service and repository layers.
- Why password hashing is different from encryption.
- Why SQL parameters prevent injection.
- Why a sale uses a database transaction.
- How the application prevents selling more than available stock.
- Why foreign keys and database constraints complement Python validation.
- How tests use a separate temporary database.
