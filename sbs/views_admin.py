"""Administration subsystem: UC-19 Manage users, UC-20 Assign role,
UC-21 System settings, UC-22 Backup database, plus the audit trail."""
import os
import shutil
from datetime import datetime

from flask import (Blueprint, flash, redirect, render_template, request,
                   send_file, session, url_for)
from werkzeug.security import generate_password_hash

from db import DB_PATH, DATA_DIR, execute, now, query
from helpers import login_required, roles

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@roles("admin")
def dashboard():
    counts = {
        "users": query("SELECT COUNT(*) AS n FROM users", one=True)["n"],
        "products": query("SELECT COUNT(*) AS n FROM products WHERE status='active'", one=True)["n"],
        "customers": query("SELECT COUNT(*) AS n FROM customers", one=True)["n"],
        "invoices": query("SELECT COUNT(*) AS n FROM invoices", one=True)["n"],
        "items": query("SELECT COUNT(*) AS n FROM invoice_items", one=True)["n"],
        "revenue": query("SELECT COALESCE(SUM(total),0) AS v FROM invoices", one=True)["v"],
    }
    by_role = query("SELECT role, COUNT(*) AS n FROM users GROUP BY role")
    recent = query("""SELECT a.*, u.full_name FROM audit_log a LEFT JOIN users u ON u.id=a.user_id
                      ORDER BY a.id DESC LIMIT 15""")
    backups = sorted(
        [f for f in os.listdir(DATA_DIR) if f.startswith("backup_")], reverse=True)[:5]
    db_size = os.path.getsize(DB_PATH) / 1024 if os.path.exists(DB_PATH) else 0
    return render_template("admin_dashboard.html", counts=counts, by_role=by_role,
                           recent=recent, backups=backups, db_size=db_size)


@bp.route("/users")
@roles("admin")
def users():
    rows = query("SELECT * FROM users ORDER BY role, username")
    return render_template("users.html", rows=rows)


@bp.route("/users/save", methods=["POST"])
@roles("admin")
def user_save():
    f = request.form
    uid = f.get("id")
    username = (f.get("username") or "").strip().lower()
    full_name = (f.get("full_name") or "").strip()
    role = f.get("role") or "cashier"
    password = f.get("password") or ""
    if not username or not full_name:
        flash("Username and full name are required.", "danger")
        return redirect(url_for("admin.users"))
    if role not in ("admin", "manager", "cashier", "customer"):
        flash("Invalid role.", "danger")
        return redirect(url_for("admin.users"))

    if uid:
        if password:
            if len(password) < 6:
                flash("Password must be at least 6 characters.", "danger")
                return redirect(url_for("admin.users"))
            execute("UPDATE users SET username=?,full_name=?,role=?,email=?,phone=?,status=?,"
                    "password_hash=? WHERE id=?",
                    (username, full_name, role, f.get("email"), f.get("phone"),
                     f.get("status") or "active", generate_password_hash(password), int(uid)))
        else:
            execute("UPDATE users SET username=?,full_name=?,role=?,email=?,phone=?,status=? WHERE id=?",
                    (username, full_name, role, f.get("email"), f.get("phone"),
                     f.get("status") or "active", int(uid)))
        flash(f"User {username} updated.", "success")
    else:
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return redirect(url_for("admin.users"))
        if query("SELECT id FROM users WHERE username=?", (username,), one=True):
            flash("That username is already taken.", "danger")
            return redirect(url_for("admin.users"))
        execute("""INSERT INTO users(username,password_hash,full_name,role,email,phone,status,created_at)
                   VALUES(?,?,?,?,?,?, 'active', ?)""",
                (username, generate_password_hash(password), full_name, role,
                 f.get("email"), f.get("phone"), now()))
        flash(f"User {username} created.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:uid>/delete", methods=["POST"])
@roles("admin")
def user_delete(uid):
    if uid == session.get("user_id"):
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("admin.users"))
    u = query("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if u:
        execute("DELETE FROM users WHERE id=?", (uid,))
        flash(f"User {u['username']} removed.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/settings", methods=["GET", "POST"])
@roles("admin")
def settings():
    if request.method == "POST":
        editable = ["store_name", "store_address", "store_phone", "currency", "tax_rate",
                    "default_discount", "lead_time_days", "service_level", "receipt_footer",
                    "loyalty_rate"]
        for key in editable:
            if key in request.form:
                execute("INSERT INTO settings(key,value) VALUES(?,?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (key, request.form.get(key)))
        execute("INSERT INTO audit_log(user_id,username,action,detail,created_at) VALUES(?,?,?,?,?)",
                (session.get("user_id"), session.get("username"), "SETTINGS", "Updated", now()))
        flash("System settings saved.", "success")
        return redirect(url_for("admin.settings"))
    items = {r["key"]: r["value"] for r in query("SELECT * FROM settings")}
    return render_template("settings.html", s=items)


@bp.route("/backup", methods=["POST"])
@roles("admin")
def backup():
    os.makedirs(DATA_DIR, exist_ok=True)
    name = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    dest = os.path.join(DATA_DIR, name)
    shutil.copy2(DB_PATH, dest)
    execute("INSERT INTO audit_log(user_id,username,action,detail,created_at) VALUES(?,?,?,?,?)",
            (session.get("user_id"), session.get("username"), "BACKUP", name, now()))
    flash(f"Backup created: {name} ({os.path.getsize(dest)/1024:.0f} KB).", "success")
    return redirect(url_for("admin.dashboard"))


@bp.route("/backup/<name>")
@roles("admin")
def download_backup(name):
    if not name.startswith("backup_") or "/" in name:
        flash("Invalid backup name.", "danger")
        return redirect(url_for("admin.dashboard"))
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        flash("Backup not found.", "danger")
        return redirect(url_for("admin.dashboard"))
    return send_file(path, as_attachment=True, download_name=name)


@bp.route("/audit")
@roles("admin")
def audit():
    rows = query("""SELECT a.*, u.full_name FROM audit_log a LEFT JOIN users u ON u.id=a.user_id
                    ORDER BY a.id DESC LIMIT 300""")
    return render_template("audit.html", rows=rows)
