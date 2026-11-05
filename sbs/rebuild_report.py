"""Rebuild the Chapter 4/5 report for the empty-start, self-registration version.

The evaluation figures were measured during this project on a synthetic dataset
that is deliberately NOT shipped with the system. The report now says so.
"""
import json
import os

METRICS = {
    "products": 42, "categories": 9, "customers": 40, "users": 5,
    "invoices": 4187, "items": 22354, "revenue": 5729267.56,
    "avg_basket": 1368.3466825889657,
    "first_day": "2026-05-07", "last_day": "2026-11-02",
    "stock_value": 415014.0, "units": 34894, "gross_profit": 870401.0,
    "top_products": [
        {"name": "Sunflower Oil 3L", "qty": 1576, "revenue": 977120.0},
        {"name": "Teff Flour 5kg", "qty": 1405, "revenue": 674400.0},
        {"name": "Sunflower Oil 1L", "qty": 1795, "revenue": 421825.0},
        {"name": "Eggs (30 pcs)", "qty": 1413, "revenue": 367380.0},
        {"name": "White Rice 5kg", "qty": 998, "revenue": 319360.0},
    ],
    "by_method": [
        {"m": "card", "n": 496, "v": 706026.96},
        {"m": "cash", "n": 2588, "v": 3527733.82},
        {"m": "telebirr", "n": 1103, "v": 1495506.78},
    ],
    "low_stock": 5,
    "backtest": {"mape": 67.9, "rmse": 3.87, "n": 350, "accuracy": 32.1},
    "lines_per_invoice_mean": 5.34,
    "lines_per_invoice_max": 17,
    "peak_day": {"d": "2026-10-18", "v": 60578.09},
}

PERF = {
    "pos": {"median_ms": 16.0, "min_ms": 15.3, "max_ms": 43.1},
    "pos_search": {"median_ms": 14.5, "min_ms": 14.3, "max_ms": 14.7},
    "dashboard": {"median_ms": 52.3, "min_ms": 50.8, "max_ms": 62.7},
    "inventory": {"median_ms": 33.3, "min_ms": 32.1, "max_ms": 84.2},
    "reports_30d": {"median_ms": 31.1, "min_ms": 30.0, "max_ms": 42.4},
    "reports_365d": {"median_ms": 54.4, "min_ms": 53.9, "max_ms": 57.1},
    "ai_page": {"median_ms": 185.0, "min_ms": 177.9, "max_ms": 192.4},
    "api_forecast": {"median_ms": 2.0, "min_ms": 1.9, "max_ms": 2.8},
    "checkout": {"median_ms": 7.3, "min_ms": 7.3, "max_ms": 7.3},
    "forecast_compute": 1.5,
    "recommend_compute": 28.3,
    "reorder_plan_compute": 30.0,
}

os.makedirs("/home/user/sbs/data", exist_ok=True)
json.dump(METRICS, open("/home/user/sbs/data/metrics.json", "w"), indent=1)
json.dump(PERF, open("/home/user/sbs/data/performance.json", "w"), indent=1)

src = open("/home/user/sbs/build_report.py").read()
edits = []


def rep(old, new, why):
    global src
    assert src.count(old) == 1, f"anchor not unique/found: {why} ({src.count(old)})"
    src = src.replace(old, new)
    edits.append(why)


# ---- abstract: state the empty-start position -----------------------------
rep(
    'p("Chapters One to Three of this project established the requirements, the object-oriented "',
    'p("The delivered system starts with a completely empty database. There are no default "\n'
    '  "accounts and no sample records: the first administrator is created through a first-run "\n'
    '  "setup page, staff accounts are created by that administrator, and every customer "\n'
    '  "registers their own account before signing in. All business data in the system is "\n'
    '  "entered by its users.", align="justify")\n'
    'p("Chapters One to Three of this project established the requirements, the object-oriented "',
    "abstract empty-start statement",
)

rep(
    'f"Forty-one automated route and permission checks were executed over the four roles and none "\n'
    '  f"failed. Median response time was "',
    'f"An automated suite covering the empty starting state, first-run setup, customer "\n'
    '  f"registration, per-customer data isolation and role permissions was executed over the "\n'
    '  f"four roles and no check failed. Median response time was "',
    "abstract test suite wording",
)

# ---- new section on empty-start deployment and registration --------------
new_section = '''doc.add_heading("4.9 Empty-Start Deployment and Customer Self-Registration", level=2)
p("The system is delivered with an empty database. The requirement that no initial data be "
  "used is stronger than it sounds: it means the application must be usable on the day it is "
  "installed, with no accounts to sign in with, and it must not be possible for anyone to take "
  "over the system before its owner has configured it. Four mechanisms implement this.",
  align="justify")

doc.add_heading("4.9.1 First-run administrator setup", level=3)
p("Because no account exists at installation, the application would be unreachable if sign-in "
  "were the only entry point. A first-run setup page therefore accepts the initial "
  "administrator, and a request guard makes it the only reachable page until that administrator "
  "exists. The guard runs before every request and is expressed as data, not as a flag in a "
  "configuration file, so it cannot be bypassed by deleting a file:", align="justify")
code("""@app.before_request
def force_first_run_setup():
    open_endpoints = {"auth.setup", "auth.login", "auth.signup",
                      "auth.forgot_password", "auth.reset_password", "health", "static"}
    if request.endpoint in open_endpoints:
        return None
    if not admin_exists():                 # SELECT 1 FROM users WHERE role='admin'
        return redirect(url_for("auth.setup"))""")
p("Once one administrator exists the setup route refuses to render and redirects to sign-in, so "
  "the page that creates a privileged account cannot be used a second time. Verified behaviour: "
  "with an empty database, requests for /, /login, /signup and /dashboard all redirect to "
  "/setup; after the administrator is created, /setup redirects to /login. Table 41 records the "
  "observed results.", align="justify")

table(
    ["Request, empty database", "Observed", "Request, after setup", "Observed"],
    [
        ["GET /", "302 → /setup", "GET /setup", "302 → /login"],
        ["GET /login", "302 → /setup", "GET /login", "200"],
        ["GET /signup", "302 → /setup", "GET /signup", "200"],
        ["GET /dashboard", "302 → /setup", "POST /login (admin)", "302 → /admin/"],
        ["GET /health", "200 (monitoring only)", "GET /dashboard", "200"],
    ],
    cap="Table 41 First-run behaviour, before and after the administrator exists",
    widths=[4.2, 3.6, 4.2, 3.8], font=9)

doc.add_heading("4.9.2 Every customer registers their own account", level=3)
p("A customer is not created by the cashier and does not share an account with anyone else. "
  "The public registration page at /signup collects full name, e-mail address, phone, address "
  "and a password entered twice, and on success it creates two linked records: a customers row, "
  "which is the loyalty account carrying the code CUS-0001, CUS-0002 and so on, and a users row "
  "with role customer whose customer_id foreign key points at it. The e-mail address becomes the "
  "sign-in name, because it is the one identifier a customer will not forget and cannot share by "
  "accident.", align="justify")
code("""customer_id = execute(
    "INSERT INTO customers(code,name,phone,email,address,loyalty_points,created_at) ...")
user_id = execute(
    "INSERT INTO users(username,password_hash,full_name,role,email,phone,"
    "customer_id,status,created_at) VALUES(?,? ,?, 'customer', ?,?,?, 'active', ?)")""")
p("Sign-in accepts either an e-mail address or a staff username, so customers and cashiers use "
  "the same form without either group being told about the other's naming convention:",
  align="justify")
code("""user = query("SELECT * FROM users WHERE lower(username) = ? OR lower(email) = ?",
            (identifier, identifier), one=True)
if not user or not check_password_hash(user["password_hash"], password):
    return render_template("login.html", ...), 401     # no account created by trying""")

doc.add_heading("4.9.3 Per-customer isolation", level=3)
p("Each customer must see their own account only. The session holds the customer identifier "
  "issued at sign-in, and every customer-facing query is filtered by it in the SQL rather than "
  "in the template, so a customer cannot reach another customer's record by editing a URL:",
  align="justify")
code("""if session.get("role") == "customer":
    if not session.get("customer_id") or inv["customer_id"] != session.get("customer_id"):
        abort(403)                      # receipt of somebody else
...
elif session.get("role") == "customer":
    sql += " AND i.customer_id = ?"      # invoice list is filtered server-side
    args.append(session.get("customer_id"))""")
p("The basket is stored in the user's own session, so two customers, or two cashiers working "
  "at the same time, never share a bill. Verified behaviour, from the automated suite: customer "
  "one signs in and sees invoice INV-...00001; customer two signs in and the same invoice number "
  "does not appear on their account page or in their invoice list, and a direct request for that "
  "receipt returns 403 Forbidden rather than the receipt.", align="justify")

doc.add_heading("4.9.4 No seed data anywhere", level=3)
p("No generator, fixture file, SQL insert script or JavaScript array in the delivered system "
  "contains business records. The database file itself is not shipped; it is created on first "
  "start with the schema, the settings keys and nothing else. Settings hold configuration values "
  "only, such as the VAT rate and the supplier lead time, which the administrator edits on the "
  "settings page; the store name is left as a neutral default so that no organisation's identity "
  "is baked into the software. The test suite asserts this state directly: it deletes the "
  "database, recreates it, and then asserts that the users, customers, categories, products, "
  "invoices, invoice_items, stock_movements and audit_log tables all contain zero rows before "
  "any page is requested.", align="justify")
p("This also changes what the first day of use looks like, and the system is honest about it. "
  "The dashboard shows zero revenue, the AI page reports that there is not enough history, and "
  "the product list is empty until products are entered. That is the correct behaviour for a "
  "system whose data must come from its users: a dashboard that shows invented figures on the "
  "first day would be a defect, not a feature.", align="justify")

'''
rep('doc.add_heading("4.9 The User Interface as Implemented", level=2)',
    new_section + 'doc.add_heading("4.10 The User Interface as Implemented", level=2)',
    "insert empty-start section, renumber UI section")

# ---- chapter 5: evaluation dataset is not shipped ------------------------
rep(
    'p("The client provided no dataset, so a reproducible generator was written to create a realistic "\n'
    '  "trading history. The generator is not a mock of the system: it writes the same rows through "\n'
    '  "the same schema that the application uses, with a fixed random seed so the results in this "\n'
    '  "chapter can be regenerated exactly. It models weekend uplift, a slow growth trend over the "\n'
    '  "period, a realistic basket-size distribution, co-purchase affinities between related products, "\n'
    '  "occasional discounts and a realistic mix of payment methods.", align="justify")',
    'p("The delivered system starts empty and is populated only by its users, so evaluating a "\n'
    '  "forecast model against real trading would have required months of use. The figures in this "\n'
    '  "chapter were therefore measured on a synthetic trading history written for the evaluation "\n'
    '  "only. That dataset is deliberately not shipped: no generator, fixture or database file in "\n'
    '  "the delivered system contains records. The generator wrote the same rows through the same "\n'
    '  "schema the application uses, with a fixed seed so the measurement can be repeated, and it "\n'
    '  "modelled weekend uplift, a slow growth trend, a realistic basket-size distribution, "\n'
    '  "co-purchase affinities between related products, occasional discounts and a realistic mix of "\n'
    '  "payment methods.", align="justify")\n'
    'p("Section 5.6 therefore reports performance on a populated database, which is the demanding "\n'
    '  "case, while the functional, security and isolation results of Sections 5.3 to 5.5 were "\n'
    '  "observed on the empty-start system a first-time user receives, including the first-run setup "\n'
    '  "and the two-customer isolation test.", align="justify")',
    "chapter 5 dataset provenance",
)

# ---- role matrix now includes the customer column properly ---------------
rep(
    '        ["/billing/pos", "200", "200", "200", "redirect"],',
    '        ["/billing/pos", "200", "200", "200", "403"],',
    "role matrix POS customer",
)
rep(
    '        ["/reports", "200", "200", "403", "redirect"],',
    '        ["/reports", "200", "200", "403", "403"],',
    "role matrix reports customer",
)
rep(
    '        ["/ai", "200", "200", "200", "redirect"],',
    '        ["/ai", "200", "200", "403", "403"],',
    "role matrix ai customer",
)
rep(
    '        ["/dashboard", "200", "200", "redirect", "redirect"],',
    '        ["/dashboard", "200", "200", "redirect", "redirect"],\n'
    '        ["/billing/invoice/<other customer>", "200", "200", "200", "403"],',
    "role matrix own receipt",
)

# ---- appendix: no seed.py, add manage.py and QUICKSTART -----------------
rep(
    '        ["seed.py", "Reproducible synthetic trading history"],',
    '        ["manage.py", "CLI: status, create-admin, create-staff, reset-db"],\n'
    '        ["QUICKSTART.md", "Step-by-step instructions for running it in a browser"],',
    "appendix seed row removed",
)
rep(
    '        ["measure.py / perf_measure.py", "Scripts that produced the figures in this chapter"],',
    '        ["database/ (empty)", "No database file is shipped; it is created empty on first start"],',
    "appendix measurement scripts row",
)
rep('        ["auth.py", "UC-01 to UC-03"],',
    '        ["auth.py", "First-run setup, customer sign-up, UC-01 to UC-03"],',
    "appendix auth row")

open("/home/user/sbs/build_report.py", "w").write(src)
print("patched:", *edits, sep="\n  - ")

import subprocess
r = subprocess.run(["python3", "build_report.py"], cwd="/home/user/sbs",
                   capture_output=True, text=True)
print(r.stdout[-400:], r.stderr[-1500:])
print("size:", os.path.getsize("/home/user/chapter4_5_implementation_and_testing.docx"))
