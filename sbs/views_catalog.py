"""Catalog & inventory subsystem: UC-09 Update stock, UC-10 Manage customer,
UC-11 View purchase history, UC-16/17 Manage inventory, UC-18 Low stock alert."""
from flask import (Blueprint, flash, redirect, render_template, request, session,
                   url_for)

from ai_engine import reorder_plan
from db import execute, now, query
from helpers import login_required, roles

bp = Blueprint("catalog", __name__)


@bp.route("/products")
@login_required
def products():
    q = (request.args.get("q") or "").strip()
    cat = request.args.get("category") or ""
    status = request.args.get("status") or "active"
    sql = """SELECT p.*, c.name AS category FROM products p
             LEFT JOIN categories c ON c.id=p.category_id WHERE 1=1"""
    args = []
    if q:
        sql += " AND (p.name LIKE ? OR p.code LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    if cat:
        sql += " AND c.name = ?"
        args.append(cat)
    if status in ("active", "inactive"):
        sql += " AND p.status = ?"
        args.append(status)
    sql += " ORDER BY p.name"
    rows = query(sql, tuple(args))
    cats = [r["name"] for r in query("SELECT name FROM categories ORDER BY name")]
    return render_template("products.html", rows=rows, q=q, cat=cat, status=status,
                           cats=cats, can_edit=session.get("role") in ("admin", "manager"))


@bp.route("/products/save", methods=["POST"])
@roles("admin", "manager")
def product_save():
    f = request.form
    pid = f.get("id")
    code = (f.get("code") or "").strip().upper()
    name = (f.get("name") or "").strip()
    if not code or not name:
        flash("Product code and name are required.", "danger")
        return redirect(url_for("catalog.products"))

    cat_name = (f.get("category") or "").strip()
    cat_id = None
    if cat_name:
        row = query("SELECT id FROM categories WHERE name = ?", (cat_name,), one=True)
        cat_id = row["id"] if row else execute("INSERT INTO categories(name) VALUES(?)", (cat_name,))

    try:
        price = float(f.get("unit_price") or 0)
        cost = float(f.get("cost_price") or 0)
        reorder = int(f.get("reorder_level") or 10)
        stock = int(f.get("stock_qty") or 0)
    except ValueError:
        flash("Numeric fields must contain valid numbers.", "danger")
        return redirect(url_for("catalog.products"))
    if price < 0 or stock < 0:
        flash("Price and stock cannot be negative.", "danger")
        return redirect(url_for("catalog.products"))

    if pid:  # update
        before = query("SELECT stock_qty FROM products WHERE id = ?", (int(pid),), one=True)
        execute(
            """UPDATE products SET code=?, name=?, category_id=?, unit=?, unit_price=?,
                    cost_price=?, reorder_level=?, stock_qty=? WHERE id=?""",
            (code, name, cat_id, f.get("unit") or "pcs", price, cost, reorder, stock, int(pid)))
        if before and before["stock_qty"] != stock:
            execute("""INSERT INTO stock_movements(product_id,change_qty,reason,user_id,created_at)
                       VALUES(?,?,?,?,?)""",
                    (int(pid), stock - before["stock_qty"], "Manual adjustment",
                     session.get("user_id"), now()))
        flash(f"{name} updated.", "success")
    else:
        existing = query("SELECT id FROM products WHERE code = ?", (code,), one=True)
        if existing:
            flash("A product with that code already exists.", "danger")
            return redirect(url_for("catalog.products"))
        new_id = execute(
            """INSERT INTO products(code,name,category_id,unit,unit_price,cost_price,
                    reorder_level,stock_qty,status,created_at)
               VALUES(?,?,?,?,?,?,?,?, 'active', ?)""",
            (code, name, cat_id, f.get("unit") or "pcs", price, cost, reorder, stock, now()))
        if stock:
            execute("""INSERT INTO stock_movements(product_id,change_qty,reason,user_id,created_at)
                       VALUES(?,?,?,?,?)""",
                    (new_id, stock, "Opening stock", session.get("user_id"), now()))
        flash(f"{name} added to the catalog.", "success")
    return redirect(url_for("catalog.products"))


@bp.route("/products/<int:pid>/toggle", methods=["POST"])
@roles("admin", "manager")
def product_toggle(pid):
    p = query("SELECT * FROM products WHERE id = ?", (pid,), one=True)
    if p:
        new = "inactive" if p["status"] == "active" else "active"
        execute("UPDATE products SET status = ? WHERE id = ?", (new, pid))
        flash(f"{p['name']} marked {new}.", "info")
    return redirect(url_for("catalog.products"))


@bp.route("/products/<int:pid>/delete", methods=["POST"])
@roles("admin", "manager")
def product_delete(pid):
    used = query("SELECT COUNT(*) AS n FROM invoice_items WHERE product_id = ?", (pid,), one=True)["n"]
    if used:
        execute("UPDATE products SET status='inactive' WHERE id=?", (pid,))
        flash("Product has sales history, so it was deactivated instead of deleted.", "warning")
    else:
        execute("DELETE FROM products WHERE id = ?", (pid,))
        flash("Product deleted.", "success")
    return redirect(url_for("catalog.products"))


@bp.route("/inventory")
@login_required
def inventory():
    plan = reorder_plan()
    low = [p for p in plan if p["urgent"]]
    movements = query(
        """SELECT m.*, p.name AS product, p.code FROM stock_movements m
           JOIN products p ON p.id=m.product_id ORDER BY m.created_at DESC LIMIT 40""")
    total_value = query("SELECT SUM(stock_qty*unit_price) AS v FROM products", one=True)["v"] or 0
    stock_units = query("SELECT SUM(stock_qty) AS v FROM products", one=True)["v"] or 0
    return render_template("inventory.html", plan=plan, low=low, movements=movements,
                           total_value=total_value, stock_units=stock_units)


@bp.route("/inventory/adjust/<int:pid>", methods=["POST"])
@roles("admin", "manager")
def adjust(pid):
    try:
        delta = int(request.form.get("delta") or 0)
    except ValueError:
        delta = 0
    reason = (request.form.get("reason") or "Manual adjustment").strip()
    p = query("SELECT * FROM products WHERE id = ?", (pid,), one=True)
    if not p or delta == 0:
        flash("Invalid adjustment.", "danger")
        return redirect(url_for("catalog.inventory"))
    new_qty = max(0, p["stock_qty"] + delta)
    execute("UPDATE products SET stock_qty = ? WHERE id = ?", (new_qty, pid))
    execute("""INSERT INTO stock_movements(product_id,change_qty,reason,user_id,created_at)
               VALUES(?,?,?,?,?)""", (pid, new_qty - p["stock_qty"], reason,
                                     session.get("user_id"), now()))
    flash(f"{p['name']}: stock set to {new_qty}.", "success")
    return redirect(url_for("catalog.inventory"))


@bp.route("/customers")
@login_required
def customers():
    q = (request.args.get("q") or "").strip()
    sql = """SELECT c.*, (SELECT COUNT(*) FROM invoices i WHERE i.customer_id=c.id) AS visits,
                    (SELECT COALESCE(SUM(total),0) FROM invoices i WHERE i.customer_id=c.id) AS spent
             FROM customers c WHERE 1=1"""
    args = []
    if q:
        sql += " AND (c.name LIKE ? OR c.phone LIKE ? OR c.code LIKE ?)"
        args += [f"%{q}%", f"%{q}%", f"%{q}%"]
    sql += " ORDER BY c.name LIMIT 200"
    rows = query(sql, tuple(args))
    return render_template("customers.html", rows=rows, q=q,
                           can_edit=session.get("role") in ("admin", "manager"))


@bp.route("/customers/save", methods=["POST"])
@roles("admin", "manager")
def customer_save():
    f = request.form
    cid = f.get("id")
    name = (f.get("name") or "").strip()
    if not name:
        flash("Customer name is required.", "danger")
        return redirect(url_for("catalog.customers"))
    if cid:
        execute("UPDATE customers SET name=?, phone=?, email=?, address=? WHERE id=?",
                (name, f.get("phone"), f.get("email"), f.get("address"), int(cid)))
        flash(f"{name} updated.", "success")
    else:
        n = query("SELECT COUNT(*) AS n FROM customers", one=True)["n"] + 1
        execute("""INSERT INTO customers(code,name,phone,email,address,loyalty_points,created_at)
                   VALUES(?,?,?,?,?,0,?)""",
                (f"CUS-{n:04d}", name, f.get("phone"), f.get("email"), f.get("address"), now()))
        flash(f"{name} added.", "success")
    return redirect(url_for("catalog.customers"))


@bp.route("/customers/<int:cid>")
@roles("admin", "manager")
def customer_detail(cid):
    c = query("SELECT * FROM customers WHERE id = ?", (cid,), one=True)
    if not c:
        flash("Customer not found.", "danger")
        return redirect(url_for("catalog.customers"))
    history = query(
        """SELECT i.*, COUNT(it.id) AS items FROM invoices i
           LEFT JOIN invoice_items it ON it.invoice_id=i.id
           WHERE i.customer_id=? GROUP BY i.id ORDER BY i.created_at DESC LIMIT 50""", (cid,))
    favourites = query(
        """SELECT it.product_name, SUM(it.qty) AS qty, SUM(it.line_total) AS value
           FROM invoice_items it JOIN invoices i ON i.id=it.invoice_id
           WHERE i.customer_id=? GROUP BY it.product_name ORDER BY qty DESC LIMIT 10""", (cid,))
    baskets = query(
        """SELECT i.invoice_no FROM invoices i WHERE i.customer_id=?""", (cid,))
    total = sum(float(h["total"]) for h in history)
    return render_template("customer_detail.html", c=c, history=history,
                           favourites=favourites, total=total, baskets=baskets)


@bp.route("/my-account")
@login_required
def my_account():
    cid = session.get("customer_id")
    if not cid:
        flash("This page is for registered customers.", "info")
        return redirect(url_for("billing.pos"))
    c = query("SELECT * FROM customers WHERE id = ?", (cid,), one=True)
    history = query("SELECT * FROM invoices WHERE customer_id=? ORDER BY created_at DESC LIMIT 30", (cid,))
    total = sum(float(h["total"]) for h in history)
    return render_template("my_account.html", c=c, history=history, total=total)
