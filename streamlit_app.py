"""Browser-based dashboard for the Inventory Management System.

This module is a Streamlit app. It reuses the same services/repositories as the
CLI, and adds read-only helper queries for dashboard tables and charts.
"""

import pandas as pd
import streamlit as st

from database.connection import get_connection, initialize_database
from services.auth_service import AuthService
from services.inventory_service import InventoryService
from repositories.user_repository import UserRepository


# Configure the page once, before any other Streamlit call.
st.set_page_config(
    page_title="Inventory Management Dashboard",
    page_icon="📦",
    layout="wide",
)

# Make sure the schema exists, then create the shared service objects.
initialize_database()
auth_service = AuthService()
inventory_service = InventoryService()


# ---------- Database read helpers ----------
def read_dataframe(query, params=()):
    """Run a read-only SQL query and return its rows as a DataFrame."""
    with get_connection() as connection:
        return pd.read_sql_query(query, connection, params=params)


@st.dialog("Reset password")
def reset_password_dialog():
    """Modal form that lets a user set a new password from the login screen."""
    st.caption("Enter your username and choose a new password.")
    username = st.text_input("Username", key="reset_username")
    new_password = st.text_input("New password", type="password", key="reset_password")
    confirm = st.text_input("Confirm new password", type="password", key="reset_confirm")
    if st.button("Reset password", width="stretch"):
        if new_password != confirm:
            st.error("The passwords do not match.")
            return
        try:
            auth_service.reset_password(username, new_password)
        except Exception as exc:
            st.error(str(exc))
        else:
            st.success("Password updated. You can sign in now.")


def show_login():
    """Render the login screen; also bootstraps the first admin account."""
    # Keep the login panel short and centered instead of full width.
    _, middle, _ = st.columns([1, 1, 1])
    with middle:
        st.title("📦 Inventory Management System")
        st.caption("Sign in to open your inventory dashboard.")

        # The first user of a new database must be an administrator.
        if not auth_service.has_users():
            st.info("No user account exists yet. Create the first administrator account.")
            with st.form("first_admin_form"):
                username = st.text_input("Admin username")
                password = st.text_input("Password", type="password")
                confirm = st.text_input("Confirm password", type="password")
                submitted = st.form_submit_button("Create administrator", width="stretch")

            if submitted:
                if password != confirm:
                    st.error("The passwords do not match.")
                else:
                    try:
                        auth_service.create_user(username, password, "admin")
                        st.success("Administrator created. You can now sign in.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
            return

        # Normal login form for existing databases.
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", width="stretch")

        if submitted:
            try:
                # Store the logged-in user in the Streamlit session.
                st.session_state["current_user"] = auth_service.login(username, password)
                st.rerun()
            except Exception:
                st.error("Invalid username or password.")

        # Open the password-reset modal from the login screen.
        if st.button("Forgot password?"):
            reset_password_dialog()


def show_overview():
    """Dashboard home: key metrics, stock chart, and recent activity."""
    st.title("Inventory Overview")
    summary = inventory_service.summary()

    # Top row: headline counts as metric cards.
    first, second, third, fourth = st.columns(4)
    first.metric("Active products", f"{summary['product_count']:,}")
    second.metric("Units in stock", f"{summary['units']:,}")
    third.metric("Low-stock products", f"{summary['low_stock']:,}")
    fourth.metric("Inventory value", f"{summary['stock_value']:,.2f}")

    # Second row: money totals.
    fifth, sixth = st.columns(2)
    fifth.metric("Total recorded sales", f"{summary['sales']:,.2f}")
    sixth.metric("Total recorded purchases", f"{summary['purchases']:,.2f}")

    # Chart 1: the 10 products holding the most stock.
    st.subheader("Top 10 products by stock quantity")
    stock_data = read_dataframe(
        """SELECT name AS product, quantity
           FROM products
           WHERE is_active = 1
           ORDER BY quantity DESC, name
           LIMIT 10"""
    )
    if stock_data.empty:
        st.info("Add products to see stock levels.")
    else:
        chart_data = stock_data.sort_values("quantity", ascending=True)
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "dataset": {"source": chart_data},
                "xAxis": {"type": "value", "name": "Stock quantity"},
                "yAxis": {"type": "category"},
                "series": [
                    {
                        "type": "bar",
                        "encode": {"x": "quantity", "y": "product"},
                        "label": {"show": True, "position": "right"},
                    }
                ],
            },
            height=60 + 22 * len(chart_data),
            alt="Top 10 products by quantity in stock",
        )

    # Chart 2: the 10 products with the highest units sold.
    st.subheader("Top 10 best-selling products")
    best_sellers = read_dataframe(
        """SELECT pr.name AS product, SUM(si.quantity) AS sold
           FROM sale_items si
           JOIN products pr ON pr.id = si.product_id
           GROUP BY pr.id
           ORDER BY sold DESC
           LIMIT 10"""
    )
    if best_sellers.empty:
        st.info("Record sales to see best-selling products.")
    else:
        chart_data = best_sellers.sort_values("sold", ascending=True)
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "dataset": {"source": chart_data},
                "xAxis": {"type": "value", "name": "Units sold"},
                "yAxis": {"type": "category"},
                "series": [
                    {
                        "type": "bar",
                        "encode": {"x": "sold", "y": "product"},
                        "label": {"show": True, "position": "right"},
                    }
                ],
            },
            height=60 + 22 * len(chart_data),
            alt="Top 10 best-selling products by units sold",
        )

    # Chart 3: total sales revenue per month.
    st.subheader("Monthly sales revenue")
    revenue_data = read_dataframe(
        """SELECT strftime('%Y-%m', created_at) AS month,
                  SUM(total_amount) AS revenue
           FROM sales
           GROUP BY month
           ORDER BY month"""
    )
    if revenue_data.empty:
        st.info("Record sales to see monthly revenue.")
    else:
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "valueFormatter": "%,d"},
                "dataset": {"source": revenue_data},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value", "name": "Revenue (₹)"},
                "series": [
                    {
                        "type": "line",
                        "smooth": True,
                        "areaStyle": {},
                        "encode": {"x": "month", "y": "revenue"},
                    }
                ],
            },
            alt="Monthly sales revenue in rupees",
        )

    # Side-by-side lists of the latest sales and purchases.
    left, right = st.columns(2)
    with left:
        st.subheader("Recent sales")
        sales = read_dataframe(
            "SELECT reference, total_amount, created_at FROM sales ORDER BY id DESC LIMIT 5"
        )
        st.dataframe(sales, width="stretch", hide_index=True)
    with right:
        st.subheader("Recent purchases")
        purchases = read_dataframe(
            "SELECT reference, total_cost, created_at FROM purchases ORDER BY id DESC LIMIT 5"
        )
        st.dataframe(purchases, width="stretch", hide_index=True)


def show_products():
    """Add new products, let admins edit/deactivate, and list all products."""
    st.title("Products")

    # Get categories and suppliers from the database for the dropdowns.
    categories = inventory_service.categories()
    suppliers = inventory_service.suppliers_list()

    # Build {id: label} maps; None means "uncategorized"/"no supplier".
    category_options = {None: "Uncategorized"}
    category_options.update({item["id"]: item["name"] for item in categories})
    supplier_options = {None: "No supplier"}
    supplier_options.update({item["id"]: item["name"] for item in suppliers})

    # Category choices for the add-product form: an "add" action first,
    # followed by the existing categories.
    add_category_key = "__add_category__"
    product_category_options = {add_category_key: "➕ Add category…"}
    product_category_options.update({item["id"]: item["name"] for item in categories})

    # Add Product Form
    with st.expander("➕ Add a new product", expanded=True):
        with st.form("add_product_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                sku = st.text_input("SKU *")
                name = st.text_input("Product name *")
                unit_price = st.number_input(
                    "Selling price",
                    min_value=0.0,
                    value=0.0,
                    step=0.01,
                )
                quantity = st.number_input(
                    "Opening stock quantity",
                    min_value=0,
                    value=0,
                    step=1,
                )
            with col2:
                reorder_level = st.number_input(
                    "Reorder level",
                    min_value=0,
                    value=5,
                    step=1,
                )
                description = st.text_area("Description")
                category_id = st.selectbox(
                    "Category",
                    options=list(product_category_options.keys()),
                    format_func=lambda key: product_category_options[key],
                    key="new_product_category",
                )
                new_category_name = st.text_input(
                    "New category name",
                    help="Required only when 'Add category…' is selected above.",
                    key="new_product_category_name",
                )
                supplier_id = st.selectbox(
                    "Supplier",
                    options=list(supplier_options.keys()),
                    format_func=lambda key: supplier_options[key],
                )
            submitted = st.form_submit_button("Add product", width="stretch")

        if submitted:
            current_user = st.session_state["current_user"]
            if category_id == add_category_key and not new_category_name.strip():
                st.error("Enter a name for the new category.")
            else:
                try:
                    # Create the category first when the "add" option was chosen.
                    if category_id == add_category_key:
                        category_id = inventory_service.add_category(new_category_name)
                    inventory_service.add_product(
                        sku, name, unit_price, quantity, reorder_level,
                        description, category_id, supplier_id, current_user.id,
                    )
                    st.success(f"Product '{name.strip()}' added successfully.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    current_user = st.session_state["current_user"]
    all_products = inventory_service.list_products()
    # Only admins may edit or deactivate products.
    if current_user.is_admin and all_products:
        st.subheader("Update a product")
        # Map "SKU - name" labels to product ids for the selectbox.
        product_options = {f'{p["sku"]} - {p["name"]}': p["id"] for p in all_products}
        label = st.selectbox(
            "Select product",
            options=list(product_options.keys()),
            key="product_edit_select",
        )
        product_id = product_options[label]
        current = inventory_service.product(product_id)
        category_keys = list(category_options.keys())
        supplier_keys = list(supplier_options.keys())
        with st.form("update_product_form"):
            col1, col2 = st.columns(2)
            with col1:
                new_name = st.text_input(
                    "Product name *", value=current["name"], key=f"edit_name_{product_id}"
                )
                new_price = st.number_input(
                    "Selling price",
                    min_value=0.0,
                    value=float(current["unit_price"]),
                    step=0.01,
                    key=f"edit_price_{product_id}",
                )
                new_reorder = st.number_input(
                    "Reorder level",
                    min_value=0,
                    value=int(current["reorder_level"]),
                    step=1,
                    key=f"edit_reorder_{product_id}",
                )
            with col2:
                new_description = st.text_area(
                    "Description",
                    value=current["description"] or "",
                    key=f"edit_desc_{product_id}",
                )
                new_category = st.selectbox(
                    "Category",
                    options=category_keys,
                    index=category_keys.index(current["category_id"])
                    if current["category_id"] in category_keys else 0,
                    format_func=lambda key: category_options[key],
                    key=f"edit_category_{product_id}",
                )
                new_supplier = st.selectbox(
                    "Supplier",
                    options=supplier_keys,
                    index=supplier_keys.index(current["supplier_id"])
                    if current["supplier_id"] in supplier_keys else 0,
                    format_func=lambda key: supplier_options[key],
                    key=f"edit_supplier_{product_id}",
                )
            saved = st.form_submit_button("Save changes", width="stretch")
        if saved:
            try:
                inventory_service.update_product(
                    product_id, new_name, new_price, new_reorder,
                    new_description, new_category, new_supplier, user=current_user,
                )
                st.success("Product updated.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

        with st.expander("Deactivate a product"):
            with st.form("deactivate_product_form"):
                confirm = st.checkbox("I confirm I want to deactivate this product.")
                deactivate = st.form_submit_button("Deactivate product", width="stretch")
            if deactivate:
                if not confirm:
                    st.warning("Tick the confirmation box first.")
                else:
                    try:
                        inventory_service.deactivate_product(product_id, user=current_user)
                        st.success("Product deactivated.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

    st.subheader("Product list")
    # Free-text search filters by SKU or name; blank shows everything.
    search = st.text_input("Search by product name or SKU")
    products = inventory_service.list_products(search=search.strip() or None)
    if products:
        frame = pd.DataFrame(products)
        # Show only the columns useful to the user, hiding internal fields.
        columns = ["sku", "name", "category_name", "supplier_name", "unit_price", "quantity", "reorder_level"]
        st.dataframe(frame[columns], width="stretch", hide_index=True)
    else:
        st.info("No matching products found.")


def show_low_stock():
    """List products at or below their reorder level."""
    st.title("⚠️ Low-stock alerts")
    products = inventory_service.low_stock_products()
    if products:
        frame = pd.DataFrame(products)
        st.warning(f"{len(frame)} product(s) are at or below their reorder level.")
        st.dataframe(
            frame[["sku", "name", "category_name", "quantity", "reorder_level"]],
            width="stretch",
            hide_index=True,
        )
    else:
        st.success("There are no low-stock products right now.")


def show_sales():
    """Record new sales, show/download receipts, and list sales history."""
    st.title("Sales history")
    current_user = st.session_state["current_user"]

    # Products keyed by a friendly "SKU - name" label for the editor.
    products = inventory_service.list_products()
    label_to_id = {f'{p["sku"]} - {p["name"]}': p["id"] for p in products}

    with st.expander("➕ Record a sale", expanded=True):
        if not products:
            st.info("Add products before recording a sale.")
        else:
            st.caption(
                "Pick products and quantities, then record the sale. "
                "Prices come from each product's selling price."
            )
            # Start the editable grid with one blank-ish line.
            initial_lines = pd.DataFrame([{"Product": next(iter(label_to_id)), "Quantity": 1}])
            with st.form("record_sale_form", clear_on_submit=True):
                edited = st.data_editor(
                    initial_lines,
                    column_config={
                        # Product cells are a dropdown of known products.
                        "Product": st.column_config.SelectboxColumn(
                            "Product",
                            options=list(label_to_id.keys()),
                            required=True,
                        ),
                        # Quantity must be a whole number of at least 1.
                        "Quantity": st.column_config.NumberColumn(
                            "Quantity",
                            min_value=1,
                            step=1,
                            required=True,
                        ),
                    },
                    num_rows="dynamic",
                    hide_index=True,
                    width="stretch",
                )
                submitted = st.form_submit_button("Record sale", width="stretch")

            if submitted:
                # Convert the edited grid rows into transaction line dicts.
                lines = []
                for _, row in edited.iterrows():
                    if pd.isna(row["Product"]) or pd.isna(row["Quantity"]):
                        continue
                    lines.append({
                        "product_id": label_to_id[row["Product"]],
                        "quantity": int(row["Quantity"]),
                    })
                if not lines:
                    st.error("Add at least one product line.")
                else:
                    try:
                        reference, total = inventory_service.record_sale(current_user.id, lines)
                        # Remember the sale so its receipt can be shown after rerun.
                        st.session_state["last_sale_reference"] = reference
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

    # If a sale was just recorded, offer its PDF receipt for download.
    last_reference = st.session_state.get("last_sale_reference")
    if last_reference:
        try:
            receipt_pdf = inventory_service.sale_receipt_pdf(last_reference)
            receipt_text = inventory_service.sale_receipt(last_reference)
        except Exception as exc:
            st.error(str(exc))
            receipt_pdf, receipt_text = None, None
        if receipt_pdf:
            st.success(f"Sale {last_reference} recorded.")
            download_col, dismiss_col = st.columns([3, 1])
            download_col.download_button(
                "Download bill (PDF)",
                data=receipt_pdf,
                file_name=f"{last_reference}.pdf",
                mime="application/pdf",
                key="download_receipt_pdf",
                width="stretch",
            )
            if dismiss_col.button("Dismiss", key="dismiss_receipt", width="stretch"):
                del st.session_state["last_sale_reference"]
                st.rerun()
            with st.expander("Preview bill"):
                st.code(receipt_text, language="text")

    # Full sales history table.
    sales = read_dataframe(
        """SELECT s.reference, s.total_amount, s.created_at, u.username
           FROM sales s JOIN users u ON u.id = s.user_id
           ORDER BY s.id DESC"""
    )
    st.subheader("Recorded sales")
    st.dataframe(sales, width="stretch", hide_index=True)

    # Allow re-downloading any past sale's PDF bill.
    if not sales.empty:
        st.subheader("Download a past bill")
        reference = st.selectbox(
            "Select a sale",
            options=sales["reference"].tolist(),
            key="past_bill_select",
        )
        try:
            past_pdf = inventory_service.sale_receipt_pdf(reference)
            st.download_button(
                f"Download bill for {reference} (PDF)",
                data=past_pdf,
                file_name=f"{reference}.pdf",
                mime="application/pdf",
                key="download_past_bill_pdf",
                width="stretch",
            )
        except Exception as exc:
            st.error(str(exc))


def show_purchases():
    """Record new purchases (stock in) and show purchase history/reports."""
    st.title("Purchase history")
    current_user = st.session_state["current_user"]

    products = inventory_service.list_products()
    suppliers = inventory_service.suppliers_list()
    # Lookup maps for turning dropdown labels into ids and default prices.
    label_to_id = {f'{p["sku"]} - {p["name"]}': p["id"] for p in products}
    price_by_id = {p["id"]: p["unit_price"] for p in products}
    supplier_options = {None: "No supplier"}
    supplier_options.update({s["id"]: s["name"] for s in suppliers})

    with st.expander("➕ Record a purchase", expanded=True):
        if not products:
            st.info("Add products before recording a purchase.")
        else:
            st.caption(
                "Pick products and quantities, then record the purchase. "
                "Each product's unit cost is taken from its price and stock is increased."
            )
            # Supplier is chosen once for the whole purchase.
            supplier_id = st.selectbox(
                "Supplier",
                options=list(supplier_options.keys()),
                format_func=lambda key: supplier_options[key],
            )
            # Start the editable grid with one example line.
            initial_lines = pd.DataFrame([{
                "Product": next(iter(label_to_id)),
                "Quantity": 1,
            }])
            with st.form("record_purchase_form", clear_on_submit=True):
                edited = st.data_editor(
                    initial_lines,
                    column_config={
                        "Product": st.column_config.SelectboxColumn(
                            "Product",
                            options=list(label_to_id.keys()),
                            required=True,
                        ),
                        "Quantity": st.column_config.NumberColumn(
                            "Quantity",
                            min_value=1,
                            step=1,
                            required=True,
                        ),
                    },
                    num_rows="dynamic",
                    hide_index=True,
                    width="stretch",
                )
                submitted = st.form_submit_button("Record purchase", width="stretch")

            if submitted:
                # Convert grid rows into purchase line dicts.
                lines = []
                for _, row in edited.iterrows():
                    if pd.isna(row["Product"]) or pd.isna(row["Quantity"]):
                        continue
                    product_id = label_to_id[row["Product"]]
                    # Unit cost always comes from the product's own price.
                    lines.append({
                        "product_id": product_id,
                        "quantity": int(row["Quantity"]),
                        "unit_cost": float(price_by_id[product_id]),
                    })
                if not lines:
                    st.error("Add at least one product line.")
                else:
                    try:
                        reference, total = inventory_service.record_purchase(
                            current_user.id, supplier_id, lines
                        )
                        st.success(f"Purchase {reference} recorded. Total cost: {total:,.2f}")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

    # Purchase history table.
    purchases = read_dataframe(
        """SELECT p.reference, p.total_cost, p.created_at,
                  COALESCE(s.name, 'No supplier') AS supplier, u.username
           FROM purchases p
           LEFT JOIN suppliers s ON s.id = p.supplier_id
           JOIN users u ON u.id = p.user_id
           ORDER BY p.id DESC"""
    )
    st.subheader("Recorded purchases")
    st.dataframe(purchases, width="stretch", hide_index=True)

    # Detailed line-item report with CSV export.
    items = inventory_service.purchase_line_items()
    st.subheader("Purchase line items")
    if items:
        columns = ["reference", "created_at", "supplier", "username",
                   "sku", "product", "quantity", "unit_cost", "line_total"]
        item_frame = pd.DataFrame(items)[columns]
        st.dataframe(item_frame, width="stretch", hide_index=True)
        st.download_button(
            "Download purchase details (CSV)",
            data=item_frame.to_csv(index=False).encode("utf-8"),
            file_name="purchase_details.csv",
            mime="text/csv",
            key="download_purchase_details",
            width="stretch",
        )
    else:
        st.info("No purchase line items yet.")


def show_users():
    """Admin-only screen: create staff accounts and list all users."""
    st.title("User management")
    current_user = st.session_state["current_user"]
    if not current_user.is_admin:
        st.error("Only administrators can manage user accounts.")
        return

    with st.expander("Create a staff account"):
        with st.form("create_staff_form"):
            username = st.text_input("New staff username")
            password = st.text_input("Temporary password", type="password")
            submitted = st.form_submit_button("Create staff account")
        if submitted:
            try:
                auth_service.create_user(username, password, "staff")
                st.success("Staff account created.")
            except Exception as exc:
                st.error(str(exc))

    # Show every account (no password fields are included).
    users = UserRepository().list_users()
    st.dataframe(pd.DataFrame(users), width="stretch", hide_index=True)


def show_suppliers():
    """Add suppliers, update existing ones, and list them all."""
    st.title("Suppliers")
    suppliers = inventory_service.suppliers_list()

    with st.expander("➕ Add a supplier", expanded=True):
        with st.form("add_supplier_form", clear_on_submit=True):
            name = st.text_input("Supplier name *")
            col1, col2 = st.columns(2)
            with col1:
                contact = st.text_input("Contact person")
                phone = st.text_input("Phone")
            with col2:
                email = st.text_input("Email")
                address = st.text_input("Address")
            submitted = st.form_submit_button("Add supplier", width="stretch")
        if submitted:
            try:
                inventory_service.add_supplier(name, contact, phone, email, address)
                st.success(f"Supplier '{name.strip()}' added.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    if suppliers:
        st.subheader("Update a supplier")
        # Map ids to names for the supplier picker.
        supplier_options = {s["id"]: s["name"] for s in suppliers}
        selected = st.selectbox(
            "Select supplier",
            options=list(supplier_options.keys()),
            format_func=lambda key: supplier_options[key],
            key="supplier_edit_select",
        )
        current = inventory_service.supplier(selected)
        # Pre-fill the form with the supplier's current values.
        with st.form("update_supplier_form"):
            name = st.text_input("Name *", value=current["name"])
            col1, col2 = st.columns(2)
            with col1:
                contact = st.text_input("Contact person", value=current["contact_person"] or "")
                phone = st.text_input("Phone", value=current["phone"] or "")
            with col2:
                email = st.text_input("Email", value=current["email"] or "")
                address = st.text_input("Address", value=current["address"] or "")
            submitted = st.form_submit_button("Save changes", width="stretch")
        if submitted:
            try:
                inventory_service.update_supplier(selected, name, contact, phone, email, address)
                st.success("Supplier updated.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    st.subheader("All suppliers")
    if suppliers:
        # Show only the useful display columns (hide created_at).
        columns = ["id", "name", "contact_person", "phone", "email", "address"]
        st.dataframe(
            pd.DataFrame(suppliers)[columns],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No suppliers yet.")


def show_stock():
    """Adjust stock manually and inspect a product's movement history."""
    st.title("Stock management")
    current_user = st.session_state["current_user"]
    products = inventory_service.list_products()

    if not products:
        st.info("Add products before adjusting stock.")
        return

    # Labels include current stock so the user sees it while choosing.
    label_to_id = {
        f'{p["sku"]} - {p["name"]} (stock: {p["quantity"]})': p["id"] for p in products
    }

    with st.expander("➕ Adjust stock", expanded=True):
        st.caption(
            "Add or remove stock and record a reason. "
            "Use a positive number to add, negative to remove."
        )
        with st.form("adjust_stock_form", clear_on_submit=True):
            label = st.selectbox("Product", options=list(label_to_id.keys()))
            # Positive change adds stock; negative change removes it.
            change = st.number_input(
                "Quantity change (+ add / - remove)",
                value=0,
                step=1,
            )
            note = st.text_input("Reason", value="Manual adjustment")
            submitted = st.form_submit_button("Apply adjustment", width="stretch")
        if submitted:
            try:
                inventory_service.adjust_stock(
                    label_to_id[label],
                    int(change),
                    current_user.id,
                    note.strip() or "Manual adjustment",
                )
                st.success("Stock updated.")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    # Show the last 50 stock movements for the selected product.
    st.subheader("Stock movement history")
    label = st.selectbox(
        "Product to inspect",
        options=list(label_to_id.keys()),
        key="stock_history_select",
    )
    history = inventory_service.stock_history(label_to_id[label])
    if history:
        frame = pd.DataFrame(history)
        st.dataframe(
            frame[["created_at", "movement_type", "quantity_change", "note", "username"]],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No stock movements recorded for this product yet.")


# ---------- App navigation ----------
# If nobody is signed in, show the login/bootstrap screen and stop here.
if "current_user" not in st.session_state:
    show_login()
else:
    current_user = st.session_state["current_user"]
    with st.sidebar:
        # Sidebar shows who is signed in and a navigation radio group.
        st.title("📦 Inventory")
        st.write(f"Signed in as **{current_user.username}**")
        st.caption(f"Role: {current_user.role.title()}")

        # "User management" is only offered to administrators.
        page = st.radio(
            "Navigation",
            ["Overview", "Products", "Stock management", "Low-stock alerts",
             "Suppliers", "Sales history", "Purchase history"]
            + (["User management"] if current_user.is_admin else []),
        )
        # Logging out clears the session user and reruns the app.
        if st.button("Log out", width="stretch"):
            del st.session_state["current_user"]
            st.rerun()

    # Render the page that matches the selected navigation item.
    if page == "Overview":
        show_overview()
    elif page == "Products":
        show_products()
    elif page == "Stock management":
        show_stock()
    elif page == "Low-stock alerts":
        show_low_stock()
    elif page == "Suppliers":
        show_suppliers()
    elif page == "Sales history":
        show_sales()
    elif page == "Purchase history":
        show_purchases()
    elif page == "User management":
        show_users()
