"""Functional test sweep: exercises every route with a Flask test client."""
import re
import sys

from app import app

app.config["TESTING"] = True
c = app.test_client()

FAILS = []


def check(method, url, data=None, expect=200, label=None):
    r = c.open(url, method=method, data=data, follow_redirects=True)
    ok = r.status_code == expect
    body = r.get_data(as_text=True)
    if ok and "Traceback" in body:
        ok = False
    if not ok:
        FAILS.append((method, url, r.status_code, body[:400]))
    print(f"{'OK  ' if ok else 'FAIL'} {method:4} {url:52} -> {r.status_code}  {len(body):7}b  {label or ''}")
    return body


# --- public ---------------------------------------------------------------
check("GET", "/", label="root redirect")
check("GET", "/login")
check("GET", "/forgot-password")
check("GET", "/health")
r = c.post("/login", data={"username": "cashier", "password": "wrong"})
print(("OK   " if r.status_code == 401 else "FAIL ") + "POST /login wrong password ->", r.status_code)
if r.status_code != 401:
    FAILS.append(("POST", "/login-bad", r.status_code, ""))

# --- role guard: cashier blocked from admin ------------------------------
check("POST", "/login", data={"username": "cashier", "password": "Smart@123"})
r = c.get("/admin/users")
print(("OK   " if r.status_code == 403 else "FAIL ") + "cashier -> /admin/users =", r.status_code)
if r.status_code != 403:
    FAILS.append(("GET", "/admin/users", r.status_code, "expected 403"))

# --- cashier workflow ----------------------------------------------------
check("GET", "/billing/pos")
check("GET", "/billing/pos?q=teff")
check("POST", "/billing/add/1", data={"qty": "2"}, label="add to basket")
check("POST", "/billing/add/8", data={"qty": "3"})
check("POST", "/billing/set/8", data={"qty": "1"})
check("GET", "/billing/api/totals?discount=5")
check("GET", "/billing/api/recommend")
body = check("POST", "/billing/checkout", data={"discount": "5", "payment_method": "cash",
                                                "amount_paid": "10000", "customer_id": "1"},
             label="checkout")
m = re.search(r"Invoice (INV-[\d-]+)", body)
print("   invoice created:", m.group(1) if m else "NOT FOUND")
check("GET", "/billing/invoices")
check("GET", "/billing/invoices?q=INV")
check("POST", "/login", data={"username": "manager", "password": "Smart@123"})
check("GET", "/billing/cannot", expect=404)  # 404 inside shell

# --- manager workflow ----------------------------------------------------
for url in ["/dashboard", "/products", "/products?status=all", "/inventory", "/customers",
            "/customers/1", "/reports", "/reports?preset=7", "/reports?preset=365",
            "/reports/export.csv?kind=sales", "/reports/export.csv?kind=products",
            "/reports/export.csv?kind=inventory", "/ai", "/ai?horizon=30",
            "/api/forecast/1", "/api/recommend", "/api/kpi", "/products?q=rice&category=Beverages"]:
    check("GET", url)
check("POST", "/products/save", data={"code": "TS-001", "name": "Test Product", "category": "Snacks",
                                      "unit": "pcs", "unit_price": "99.5", "cost_price": "70",
                                      "reorder_level": "5", "stock_qty": "12"}, label="create product")
check("POST", "/inventory/adjust/1", data={"delta": "40", "reason": "Restock"}, label="restock")
check("POST", "/customers/save", data={"name": "Test Customer", "phone": "0911000000"}, label="create customer")

# --- admin workflow ------------------------------------------------------
check("POST", "/login", data={"username": "admin", "password": "Smart@123"})
for url in ["/admin/", "/admin/users", "/admin/settings", "/admin/audit", "/dashboard", "/ai"]:
    check("GET", url)
check("POST", "/admin/settings", data={"store_name": "Mesob Supermarket", "tax_rate": "15",
                                       "currency": "ETB", "lead_time_days": "5",
                                       "service_level": "95", "default_discount": "0",
                                       "loyalty_rate": "1", "store_address": "Debre Berhan",
                                       "store_phone": "000", "receipt_footer": "Thanks"}, label="save settings")
check("POST", "/admin/backup", label="backup")
check("POST", "/admin/users/save", data={"username": "cashier3", "full_name": "Test Cashier",
                                         "role": "cashier", "password": "Smart@123"}, label="create user")

# --- customer registration & portal --------------------------------------
c.get("/logout")
# 1. Customer cannot sign in before creating an account
r = c.post("/login", data={"username": "newcustomer@mesob.example", "password": "Password123"})
print(("OK   " if r.status_code == 401 else "FAIL ") + "unregistered customer cannot sign in ->", r.status_code)
if r.status_code != 401:
    FAILS.append(("POST", "/login-unregistered", r.status_code, "expected 401"))

# 2. Customer visits registration (signup) page
check("GET", "/signup", label="customer signup page")

# 3. Customer registers their own account
check("POST", "/signup", data={
    "full_name": "New Customer",
    "email": "newcustomer@mesob.example",
    "phone": "0911223344",
    "address": "Kebele 03, Debre Berhan",
    "password": "Password123",
    "confirm": "Password123",
}, label="customer registration")

# 4. Customer signs in with their registered email & password
check("POST", "/login", data={"username": "newcustomer@mesob.example", "password": "Password123"}, label="customer login with email")

# 5. Customer views their own account
check("GET", "/my-account", label="customer my-account")

# 6. Customer is forbidden from POS
r = c.get("/billing/pos")
print(("OK   " if r.status_code == 403 else "FAIL ") + "customer -> /billing/pos =", r.status_code)
if r.status_code != 403:
    FAILS.append(("GET", "/billing/pos-customer", r.status_code, "expected 403"))

print("\n" + "=" * 70)
print("FAILURES:", len(FAILS))
for f in FAILS:
    print(f)
sys.exit(1 if FAILS else 0)
