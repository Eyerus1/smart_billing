"""Shared request helpers: authentication guards, settings, formatting, audit."""
from functools import wraps

from flask import abort, flash, g, redirect, request, session, url_for

from db import now, query

ROLE_LABEL = {
    "admin": "Administrator",
    "manager": "Manager",
    "cashier": "Cashier",
    "customer": "Customer",
}


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapper


def roles(*allowed):
    """Role-based access control (Table 29 of the design document)."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if session.get("role") not in allowed:
                abort(403)
            return view(*args, **kwargs)

        return wrapper

    return decorator


def get_setting(key, default=None):
    row = query("SELECT value FROM settings WHERE key = ?", (key,), one=True)
    return row["value"] if row else default


def setting_float(key, default=0.0):
    try:
        return float(get_setting(key, default))
    except (TypeError, ValueError):
        return float(default)


def money(value):
    try:
        return f"{float(value or 0):,.2f}"
    except (TypeError, ValueError):
        return "0.00"


def log_action(action, detail=""):
    from db import execute

    execute(
        "INSERT INTO audit_log(user_id, username, action, detail, created_at) VALUES(?,?,?,?,?)",
        (session.get("user_id"), session.get("username"), action, detail, now()),
    )


def cart():
    return session.setdefault("cart", {})


def cart_count():
    return sum(int(q) for q in session.get("cart", {}).values())
