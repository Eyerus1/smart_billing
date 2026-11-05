"""Command-line utilities.

    python3 manage.py status            # show row counts and whether setup is done
    python3 manage.py drop-customers    # drop all customer data only (keeps products & staff)
    python3 manage.py create-admin      # create an administrator without the browser
    python3 manage.py reset-db          # delete all data (asks for confirmation)
    python3 manage.py create-staff      # create a manager or cashier account

Nothing here inserts sample business data. The system starts empty by design.
"""
import argparse
import getpass
import os
import sys

from werkzeug.security import generate_password_hash

from db import DB_PATH, connect, init_db, now


def _ask(label, default=None):
    val = input(f"{label}{f' [{default}]' if default else ''}: ").strip()
    return val or default


def _password():
    pwd = getpass.getpass("Password (min 8 characters): ")
    if len(pwd) < 8:
        sys.exit("Password too short.")
    if pwd != getpass.getpass("Repeat password: "):
        sys.exit("Passwords do not match.")
    return pwd


def status(_args):
    conn = connect()
    tables = ["users", "customers", "categories", "products", "invoices",
              "invoice_items", "stock_movements", "audit_log"]
    print(f"Database: {DB_PATH}")
    print(f"{'table':<18}{'rows'}")
    total = 0
    for t in tables:
        n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        total += n
        print(f"{t:<18}{n}")
    admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
    cust_users = conn.execute("SELECT COUNT(*) FROM users WHERE role='customer'").fetchone()[0]
    customers = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    print(f"\nAdministrator accounts: {admins}")
    print(f"Registered customer users: {cust_users}")
    print(f"Customer records: {customers}")
    print("Setup required" if admins == 0 else "Setup complete")
    print("EMPTY database — all data will come from user input" if total == 0 else "")
    conn.close()


def drop_customers(args):
    conn = connect()
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("UPDATE invoices SET customer_id = NULL")
    conn.execute("UPDATE users SET customer_id = NULL WHERE role = 'customer'")
    u_del = conn.execute("DELETE FROM users WHERE role = 'customer'").rowcount
    c_del = conn.execute("DELETE FROM customers").rowcount
    conn.execute("DELETE FROM sqlite_sequence WHERE name = 'customers'")
    conn.execute("DELETE FROM audit_log WHERE username = 'customer'")
    conn.commit()
    conn.close()
    print(f"Customer data dropped successfully.")
    print(f"Removed: {c_del} customer records, {u_del} customer user accounts.")
    print("Invoices preserved as walk-in sales. Customer ID sequence reset to 1.")


def create_admin(args):
    init_db()
    conn = connect()
    username = args.username or _ask("Admin username")
    full_name = args.full_name or _ask("Full name")
    email = args.email or _ask("E-mail", "")
    pwd = args.password or _password()
    if conn.execute("SELECT 1 FROM users WHERE lower(username)=lower(?)", (username,)).fetchone():
        sys.exit("That username already exists.")
    conn.execute(
        """INSERT INTO users(username,password_hash,full_name,role,email,status,created_at)
           VALUES(?,?,?, 'admin', ?, 'active', ?)""",
        (username.lower(), generate_password_hash(pwd), full_name, email or None, now()))
    conn.commit()
    conn.close()
    print(f"Administrator '{username}' created. Sign in at http://127.0.0.1:5000/login")


def create_staff(args):
    init_db()
    conn = connect()
    role = args.role or _ask("Role (manager/cashier)", "cashier")
    if role not in ("manager", "cashier"):
        sys.exit("Role must be manager or cashier.")
    username = args.username or _ask("Username")
    full_name = args.full_name or _ask("Full name")
    email = args.email or _ask("E-mail", "")
    pwd = args.password or _password()
    if conn.execute("SELECT 1 FROM users WHERE lower(username)=lower(?)", (username,)).fetchone():
        sys.exit("That username already exists.")
    conn.execute(
        """INSERT INTO users(username,password_hash,full_name,role,email,status,created_at)
           VALUES(?,?,?,?,?, 'active', ?)""",
        (username.lower(), generate_password_hash(pwd), full_name, role, email or None, now()))
    conn.commit()
    conn.close()
    print(f"{role.title()} '{username}' created.")


def reset_db(args):
    if not args.yes:
        if input(f"Delete ALL data in {DB_PATH}? Type YES to continue: ") != "YES":
            sys.exit("Cancelled.")
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()
    print("Database reset. It is now empty; run the browser setup to create an administrator.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Smart Billing System utilities")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status").set_defaults(func=status)
    sub.add_parser("drop-customers").set_defaults(func=drop_customers)

    p = sub.add_parser("create-admin")
    p.add_argument("--username")
    p.add_argument("--full-name", dest="full_name")
    p.add_argument("--email")
    p.add_argument("--password")
    p.set_defaults(func=create_admin)

    p = sub.add_parser("create-staff")
    p.add_argument("--role")
    p.add_argument("--username")
    p.add_argument("--full-name", dest="full_name")
    p.add_argument("--email")
    p.add_argument("--password")
    p.set_defaults(func=create_staff)

    p = sub.add_parser("reset-db")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(func=reset_db)

    args = ap.parse_args()
    args.func(args)
