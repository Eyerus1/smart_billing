"""UC-01 Login, UC-02 Logout, UC-03 Forgot password."""
from flask import (Blueprint, flash, redirect, render_template, request, session,
                   url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute, now, query

bp = Blueprint("auth", __name__)


def _landing(role):
    return {
        "admin": "admin.dashboard",
        "manager": "reports.dashboard",
        "cashier": "billing.pos",
        "customer": "catalog.my_account",
    }.get(role, "reports.dashboard")


@bp.route("/", methods=["GET"])
def index():
    if session.get("user_id"):
        return redirect(url_for(_landing(session.get("role"))))
    return redirect(url_for("auth.login"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = query(
            "SELECT * FROM users WHERE lower(username) = lower(?) OR lower(email) = lower(?)",
            (identifier, identifier),
            one=True,
        )
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "danger")
            return render_template("login.html", username=identifier), 401
        if user["status"] != "active":
            flash("This account is disabled. Contact the administrator.", "danger")
            return render_template("login.html", username=identifier), 403

        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["role"] = user["role"]
        session["customer_id"] = user["customer_id"]
        execute("INSERT INTO audit_log(user_id,username,action,detail,created_at) VALUES(?,?,?,?,?)",
                (user["id"], user["username"], "LOGIN", request.remote_addr or "", now()))
        flash(f"Welcome back, {user['full_name']}.", "success")
        nxt = request.args.get("next")
        if nxt and nxt.startswith("/"):
            return redirect(nxt)
        return redirect(url_for(_landing(user["role"])))

    if session.get("user_id"):
        return redirect(url_for(_landing(session.get("role"))))
    return render_template("login.html", username="")


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if session.get("user_id"):
        return redirect(url_for(_landing(session.get("role"))))

    form = {}
    if request.method == "POST":
        form = {
            "full_name": (request.form.get("full_name") or "").strip(),
            "email": (request.form.get("email") or "").strip().lower(),
            "phone": (request.form.get("phone") or "").strip(),
            "address": (request.form.get("address") or "").strip(),
        }
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm") or ""

        if not form["full_name"]:
            flash("Full name is required.", "danger")
            return render_template("signup.html", form=form), 400
        if not form["email"] or "@" not in form["email"]:
            flash("A valid e-mail address is required.", "danger")
            return render_template("signup.html", form=form), 400
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
            return render_template("signup.html", form=form), 400
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("signup.html", form=form), 400

        # Check if username or email already exists
        existing = query(
            "SELECT id FROM users WHERE lower(username) = lower(?) OR lower(email) = lower(?)",
            (form["email"], form["email"]),
            one=True,
        )
        if existing:
            flash("An account with that e-mail address already exists. Please sign in.", "danger")
            return render_template("signup.html", form=form), 400

        # Customer code generation
        max_id = query("SELECT MAX(id) AS m FROM customers", one=True)["m"] or 0
        code = f"CUS-{(max_id + 1):04d}"
        created = now()

        customer_id = execute(
            """INSERT INTO customers(code, name, phone, email, address, loyalty_points, created_at)
               VALUES(?, ?, ?, ?, ?, 0, ?)""",
            (code, form["full_name"], form["phone"] or None, form["email"], form["address"] or None, created),
        )

        user_id = execute(
            """INSERT INTO users(username, password_hash, full_name, role, email, phone, customer_id, status, created_at)
               VALUES(?, ?, ?, 'customer', ?, ?, ?, 'active', ?)""",
            (
                form["email"],
                generate_password_hash(password),
                form["full_name"],
                form["email"],
                form["phone"] or None,
                customer_id,
                created,
            ),
        )

        execute(
            "INSERT INTO audit_log(user_id, username, action, detail, created_at) VALUES(?, ?, ?, ?, ?)",
            (user_id, form["email"], "SIGNUP", f"Customer account {code} created", created),
        )

        flash("Account created successfully! You can now sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("signup.html", form=form)


@bp.route("/setup", methods=["GET", "POST"])
def setup():
    admin = query("SELECT id FROM users WHERE role = 'admin' LIMIT 1", one=True)
    if admin:
        flash("The system is already configured.", "info")
        return redirect(url_for("auth.login"))

    form = {}
    if request.method == "POST":
        form = {
            "username": (request.form.get("username") or "").strip().lower(),
            "full_name": (request.form.get("full_name") or "").strip(),
            "email": (request.form.get("email") or "").strip(),
            "phone": (request.form.get("phone") or "").strip(),
        }
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm") or ""

        if not form["username"] or not form["full_name"]:
            flash("Username and full name are required.", "danger")
            return render_template("setup.html", form=form), 400
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
            return render_template("setup.html", form=form), 400
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("setup.html", form=form), 400

        created = now()
        execute(
            """INSERT INTO users(username, password_hash, full_name, role, email, phone, status, created_at)
               VALUES(?, ?, ?, 'admin', ?, ?, 'active', ?)""",
            (form["username"], generate_password_hash(password), form["full_name"],
             form["email"] or None, form["phone"] or None, created),
        )
        flash("Administrator account created. You can now sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("setup.html", form=form)


@bp.route("/logout")
def logout():
    if session.get("user_id"):
        execute("INSERT INTO audit_log(user_id,username,action,detail,created_at) VALUES(?,?,?,?,?)",
                (session.get("user_id"), session.get("username"), "LOGOUT", "", now()))
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    code = None
    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip()
        user = query(
            "SELECT * FROM users WHERE lower(username) = lower(?) OR lower(email) = lower(?)",
            (identifier, identifier),
            one=True,
        )
        if user:
            import random

            code = f"{random.randint(100000, 999999)}"
            execute("UPDATE users SET reset_code = ? WHERE id = ?", (code, user["id"]))
            flash("A reset code has been generated. Enter it below with a new password.", "info")
            return render_template("forgot.html", code=code, username=identifier)
        flash("No account matches that username or email.", "danger")
    return render_template("forgot.html", code=code, username="")


@bp.route("/reset-password", methods=["POST"])
def reset_password():
    identifier = (request.form.get("username") or "").strip()
    code = (request.form.get("code") or "").strip()
    new = request.form.get("password") or ""
    user = query(
        "SELECT * FROM users WHERE lower(username) = lower(?) OR lower(email) = lower(?)",
        (identifier, identifier),
        one=True,
    )
    if not user or not user["reset_code"] or user["reset_code"] != code:
        flash("Invalid or expired reset code.", "danger")
        return redirect(url_for("auth.forgot_password"))
    if len(new) < 6:
        flash("Password must be at least 6 characters.", "danger")
        return redirect(url_for("auth.forgot_password"))
    execute("UPDATE users SET password_hash = ?, reset_code = NULL WHERE id = ?",
            (generate_password_hash(new), user["id"]))
    flash("Password updated. You can now sign in.", "success")
    return redirect(url_for("auth.login"))
