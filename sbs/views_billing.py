"""Billing subsystem: UC-04 Search product, UC-05 Process billing,
UC-06 Calculate total, UC-07 Record payment, UC-08 Print/save invoice."""
from datetime import datetime

from flask import (Blueprint, flash, jsonify, redirect, render_template,
                   request, session, url_for)

from ai_engine import recommend
from db import execute, now, query, today
from helpers import (cart, cart_count, get_setting, login_required, money,
                     roles, setting_float)

bp = Blueprint("billing", __name__, url_prefix="/billing")


def _cart_lines():
    c = cart()
    lines, subtotal = [], 0.0
    for pid, qty in c.items():
        p = query("SELECT * FROM products WHERE id = ?", (int(pid),), one=True)
        if not p:
            continue
        qty = int(qty)
        line = round(p["unit_price"] * qty, 2)
        subtotal += line
        lines.append({
            "product": p, "qty": qty, "line_total": line,
            "short": qty > p["stock_qty"],
        })
    return lines, round(subtotal, 2)


def _totals(subtotal, discount):
    tax_rate = setting_float("tax_rate", 15.0) / 100.0
    discount = min(max(discount, 0.0), subtotal)
    tax = round((subtotal - discount) * tax_rate, 2)
    total = round(subtotal - discount + tax, 2)
    return discount, tax, total


@bp.route("/pos")
@roles("admin", "manager", "cashier")
def pos():
    q = (request.args.get("q") or "").strip()
    if q:
        products = query(
            """SELECT p.*, c.name AS category FROM products p
               LEFT JOIN categories c ON c.id=p.category_id
               WHERE p.status='active' AND (p.name LIKE ? OR p.code LIKE ? OR c.name LIKE ?)
               ORDER BY p.name LIMIT 40""",
            (f"%{q}%", f"%{q}%", f"%{q}%"))
    else:
        products = query(
            """SELECT p.*, c.name AS category FROM products p
               LEFT JOIN categories c ON c.id=p.category_id
               WHERE p.status='active' ORDER BY p.name LIMIT 40""")
    lines, subtotal = _cart_lines()
    discount_in = request.args.get("discount")
    discount = float(discount_in) if discount_in not in (None, "") else setting_float("default_discount", 0)
    discount, tax, total = _totals(subtotal, discount)
    seeds = [int(p) for p in cart().keys()]
    recs = recommend(seed_products=seeds, customer_id=session.get("customer_id"), limit=4)
    customers = query("SELECT id, code, name FROM customers ORDER BY name LIMIT 200")
    return render_template("pos.html", products=products, lines=lines, subtotal=subtotal,
                           discount=discount, tax=tax, total=total, q=q, recs=recs,
                           customers=customers,
                           tax_rate=setting_float("tax_rate", 15.0))


@bp.route("/add/<int:pid>", methods=["POST"])
@roles("admin", "manager", "cashier")
def add(pid):
    p = query("SELECT * FROM products WHERE id = ? AND status='active'", (pid,), one=True)
    if not p:
        flash("Product not found.", "danger")
        return redirect(url_for("billing.pos"))
    qty = max(1, int(request.form.get("qty") or 1))
    c = cart()
    new_qty = c.get(str(pid), 0) + qty
    if new_qty > p["stock_qty"]:
        flash(f"Only {p['stock_qty']} unit(s) of {p['name']} in stock.", "warning")
        new_qty = p["stock_qty"]
    if new_qty <= 0:
        flash(f"{p['name']} is out of stock.", "danger")
        return redirect(url_for("billing.pos"))
    c[str(pid)] = new_qty
    session["cart"] = c
    return redirect(url_for("billing.pos", **request.args))


@bp.route("/set/<int:pid>", methods=["POST"])
@roles("admin", "manager", "cashier")
def set_qty(pid):
    c = cart()
    try:
        qty = int(request.form.get("qty") or 0)
    except ValueError:
        qty = 0
    p = query("SELECT * FROM products WHERE id = ?", (pid,), one=True)
    if p and qty > p["stock_qty"]:
        qty = p["stock_qty"]
        flash(f"Stock limit reached for {p['name']}.", "warning")
    if qty <= 0:
        c.pop(str(pid), None)
    else:
        c[str(pid)] = qty
    session["cart"] = c
    return redirect(url_for("billing.pos"))


@bp.route("/remove/<int:pid>", methods=["POST"])
@roles("admin", "manager", "cashier")
def remove(pid):
    c = cart()
    c.pop(str(pid), None)
    session["cart"] = c
    return redirect(url_for("billing.pos"))


@bp.route("/clear", methods=["POST"])
@roles("admin", "manager", "cashier")
def clear():
    session["cart"] = {}
    return redirect(url_for("billing.pos"))


@bp.route("/checkout", methods=["POST"])
@roles("admin", "manager", "cashier")
def checkout():
    lines, subtotal = _cart_lines()
    if not lines:
        flash("Add at least one product before checking out.", "warning")
        return redirect(url_for("billing.pos"))

    for ln in lines:
        if ln["short"]:
            flash(f"Insufficient stock for {ln['product']['name']}.", "danger")
            return redirect(url_for("billing.pos"))

    discount_in = request.form.get("discount") or 0
    try:
        discount = float(discount_in)
    except ValueError:
        discount = 0.0
    discount, tax, total = _totals(subtotal, discount)

    method = request.form.get("payment_method") or "cash"
    try:
        paid = float(request.form.get("amount_paid") or total)
    except ValueError:
        paid = total
    if paid + 1e-9 < total:
        flash(f"Amount received ({money(paid)} ETB) is less than the total ({money(total)} ETB).", "danger")
        return redirect(url_for("billing.pos"))
    change = round(paid - total, 2)

    customer_id = request.form.get("customer_id") or None
    customer_id = int(customer_id) if customer_id and customer_id.isdigit() else None
    if customer_id and not query("SELECT 1 FROM customers WHERE id = ?", (customer_id,), one=True):
        customer_id = None

    when = now()
    seq = query("SELECT COUNT(*) AS n FROM invoices WHERE substr(created_at,1,10)=?", (today(),), one=True)["n"] + 1
    inv_no = f"INV-{datetime.now().strftime('%Y%m%d')}-{seq:05d}"
    inv_id = execute(
        """INSERT INTO invoices(invoice_no,customer_id,cashier_id,subtotal,discount,tax,total,
                payment_method,amount_paid,change_due,status,created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?, 'completed', ?)""",
        (inv_no, customer_id, session.get("user_id"), subtotal, discount, tax, total,
         method, paid, change, when),
    )
    for ln in lines:
        p = ln["product"]
        execute(
            """INSERT INTO invoice_items(invoice_id,product_id,product_name,qty,unit_price,line_total)
               VALUES(?,?,?,?,?,?)""",
            (inv_id, p["id"], p["name"], ln["qty"], p["unit_price"], ln["line_total"]))
        execute("UPDATE products SET stock_qty = stock_qty - ? WHERE id = ?", (ln["qty"], p["id"]))
        execute(
            """INSERT INTO stock_movements(product_id,change_qty,reason,user_id,created_at)
               VALUES(?,?,?,?,?)""",
            (p["id"], -ln["qty"], f"Sale {inv_no}", session.get("user_id"), when))

    if customer_id:
        points = int(total // setting_float("loyalty_rate", 1.0 or 1.0) // 100)
        execute("UPDATE customers SET loyalty_points = loyalty_points + ? WHERE id = ?",
                (max(points, 1), customer_id))

    execute("INSERT INTO audit_log(user_id,username,action,detail,created_at) VALUES(?,?,?,?,?)",
            (session.get("user_id"), session.get("username"), "SALE", f"{inv_no} total {total}", when))
    session["cart"] = {}
    flash(f"Sale completed. Invoice {inv_no} recorded.", "success")
    return redirect(url_for("billing.receipt", invoice_id=inv_id))


@bp.route("/invoice/<int:invoice_id>")
@login_required
def receipt(invoice_id):
    inv = query("SELECT * FROM invoices WHERE id = ?", (invoice_id,), one=True)
    if not inv:
        flash("Invoice not found.", "danger")
        if session.get("role") == "customer":
            return redirect(url_for("catalog.my_account"))
        return redirect(url_for("billing.pos"))
    if session.get("role") == "customer":
        if not session.get("customer_id") or inv["customer_id"] != session.get("customer_id"):
            from flask import abort
            abort(403)
    if session.get("role") == "cashier" and inv["cashier_id"] != session.get("user_id"):
        # cashiers may view any receipt for reprinting; managers only view
        pass
    items = query("SELECT * FROM invoice_items WHERE invoice_id = ?", (invoice_id,))
    cashier = query("SELECT full_name FROM users WHERE id = ?", (inv["cashier_id"],), one=True)
    customer = query("SELECT * FROM customers WHERE id = ?", (inv["customer_id"],), one=True) if inv["customer_id"] else None
    return render_template("receipt.html", inv=inv, items=items, cashier=cashier, customer=customer)


@bp.route("/invoices")
@login_required
def invoices():
    q = (request.args.get("q") or "").strip()
    date_from = request.args.get("from") or ""
    date_to = request.args.get("to") or ""
    sql = """SELECT i.*, u.full_name AS cashier, c.name AS customer
             FROM invoices i LEFT JOIN users u ON u.id=i.cashier_id
             LEFT JOIN customers c ON c.id=i.customer_id WHERE 1=1"""
    args = []
    if q:
        sql += " AND (i.invoice_no LIKE ? OR c.name LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    if date_from:
        sql += " AND substr(i.created_at,1,10) >= ?"
        args.append(date_from)
    if date_to:
        sql += " AND substr(i.created_at,1,10) <= ?"
        args.append(date_to)
    if session.get("role") == "cashier":
        sql += " AND i.cashier_id = ?"
        args.append(session.get("user_id"))
    elif session.get("role") == "customer":
        sql += " AND i.customer_id = ?"
        args.append(session.get("customer_id"))
    sql += " ORDER BY i.created_at DESC, i.id DESC LIMIT 200"
    rows = query(sql, tuple(args))
    return render_template("invoices.html", rows=rows, q=q, date_from=date_from, date_to=date_to)


@bp.route("/api/totals")
@login_required
def api_totals():
    lines, subtotal = _cart_lines()
    try:
        discount = float(request.args.get("discount") or 0)
    except ValueError:
        discount = 0.0
    discount, tax, total = _totals(subtotal, discount)
    return jsonify(subtotal=subtotal, discount=discount, tax=tax, total=total,
                   count=cart_count(), lines=len(lines))


@bp.route("/api/recommend")
@login_required
def api_recommend():
    seeds = [int(p) for p in cart().keys()]
    return jsonify(recommend(seed_products=seeds, customer_id=session.get("customer_id"), limit=6))
