"""Reporting & AI analysis subsystem: UC-12/13/14 reports, UC-15 Predict sales,
UC-23 Recommend products, plus the manager dashboard and analytics."""
import csv
import io
from datetime import datetime, timedelta

from flask import (Blueprint, Response, jsonify, render_template, request,
                   session)

import charts
from ai_engine import (backtest, daily_revenue_series, forecast_product,
                       recommend, reorder_plan, revenue_forecast)
from db import query, today
from helpers import get_setting, login_required, money, roles, setting_float

bp = Blueprint("reports", __name__)


# --------------------------------------------------------------------------
# dashboard
# --------------------------------------------------------------------------
@bp.route("/dashboard")
@login_required
def dashboard():
    today_str = today()
    kpi_today = query(
        """SELECT COALESCE(SUM(total),0) AS revenue, COUNT(*) AS invoices,
                  COALESCE(AVG(total),0) AS avg_basket
           FROM invoices WHERE status='completed' AND substr(created_at,1,10)=?""",
        (today_str,), one=True)
    items_today = query(
        """SELECT COALESCE(SUM(it.qty),0) AS q FROM invoice_items it
           JOIN invoices i ON i.id=it.invoice_id
           WHERE substr(i.created_at,1,10)=?""", (today_str,), one=True)["q"]

    week_start = (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d")
    kpi_week = query(
        """SELECT COALESCE(SUM(total),0) AS revenue, COUNT(*) AS invoices
           FROM invoices WHERE status='completed' AND substr(created_at,1,10)>=?""",
        (week_start,), one=True)

    month_start = datetime.now().strftime("%Y-%m-01")
    kpi_month = query(
        """SELECT COALESCE(SUM(total),0) AS revenue, COUNT(*) AS invoices
           FROM invoices WHERE status='completed' AND substr(created_at,1,10)>=?""",
        (month_start,), one=True)

    series = daily_revenue_series(30)
    top = query(
        """SELECT it.product_name AS label, SUM(it.qty) AS value, SUM(it.line_total) AS revenue
           FROM invoice_items it JOIN invoices i ON i.id=it.invoice_id
           WHERE substr(i.created_at,1,10)>=? GROUP BY it.product_name
           ORDER BY value DESC LIMIT 8""", (series[0]["date"],))
    cats = query(
        """SELECT COALESCE(c.name,'Uncategorised') AS label, SUM(it.line_total) AS value
           FROM invoice_items it JOIN products p ON p.id=it.product_id
           LEFT JOIN categories c ON c.id=p.category_id
           JOIN invoices i ON i.id=it.invoice_id
           WHERE substr(i.created_at,1,10)>=? GROUP BY label ORDER BY value DESC""",
        (series[0]["date"],))

    plan = reorder_plan()
    low = [p for p in plan if p["urgent"]][:8]
    forecast = revenue_forecast(7)
    stats = query(
        """SELECT COUNT(*) AS n FROM invoice_items it JOIN invoices i ON i.id=it.invoice_id
           WHERE substr(i.created_at,1,10)>=?""", (series[0]["date"],), one=True)["n"]

    return render_template(
        "dashboard.html",
        kpi_today=kpi_today, items_today=items_today, kpi_week=kpi_week, kpi_month=kpi_month,
        series=series, top=top, cats=cats, low=low, forecast=forecast, plan=plan[:6],
        chart_revenue=charts.line_chart(series, height=230),
        chart_top=charts.bar_chart(top, horizontal=True, height=250, color="#14b8a6"),
        chart_cats=charts.donut([{"label": c["label"], "value": float(c["value"])} for c in cats]),
        chart_forecast=charts.line_chart(forecast, value_key="revenue", label_key="label",
                                         band=("low", "high"), height=200, color="#6366f1"),
        item_count=stats,
    )


# --------------------------------------------------------------------------
# reports
# --------------------------------------------------------------------------
def _range():
    preset = request.args.get("preset") or "30"
    date_from = request.args.get("from") or ""
    date_to = request.args.get("to") or ""
    if preset == "custom" and date_from and date_to:
        return date_from, date_to, "custom"
    days = {"7": 7, "30": 30, "90": 90, "365": 365}.get(preset, 30)
    return ((datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d"),
            today(), preset)


@bp.route("/reports")
@roles("admin", "manager")
def reports():
    date_from, date_to, preset = _range()
    summary = query(
        """SELECT COUNT(*) AS invoices, COALESCE(SUM(total),0) AS revenue,
                  COALESCE(SUM(discount),0) AS discount, COALESCE(SUM(tax),0) AS tax,
                  COALESCE(AVG(total),0) AS avg_basket
           FROM invoices WHERE status='completed'
             AND substr(created_at,1,10) BETWEEN ? AND ?""",
        (date_from, date_to), one=True)
    units = query(
        """SELECT COALESCE(SUM(it.qty),0) AS q FROM invoice_items it
           JOIN invoices i ON i.id=it.invoice_id
           WHERE substr(i.created_at,1,10) BETWEEN ? AND ?""",
        (date_from, date_to), one=True)["q"]
    by_day = query(
        """SELECT substr(created_at,1,10) AS date, SUM(total) AS revenue, COUNT(*) AS invoices
           FROM invoices WHERE status='completed' AND substr(created_at,1,10) BETWEEN ? AND ?
           GROUP BY date ORDER BY date""", (date_from, date_to))
    by_product = query(
        """SELECT it.product_name AS product, SUM(it.qty) AS qty, SUM(it.line_total) AS revenue,
                  SUM(it.qty*it.unit_price - it.qty*p.cost_price) AS profit
           FROM invoice_items it JOIN invoices i ON i.id=it.invoice_id
           JOIN products p ON p.id=it.product_id
           WHERE substr(i.created_at,1,10) BETWEEN ? AND ?
           GROUP BY it.product_name ORDER BY revenue DESC LIMIT 25""",
        (date_from, date_to))
    by_cat = query(
        """SELECT COALESCE(c.name,'Uncategorised') AS label, SUM(it.line_total) AS value,
                  SUM(it.qty) AS qty
           FROM invoice_items it JOIN products p ON p.id=it.product_id
           LEFT JOIN categories c ON c.id=p.category_id
           JOIN invoices i ON i.id=it.invoice_id
           WHERE substr(i.created_at,1,10) BETWEEN ? AND ?
           GROUP BY label ORDER BY value DESC""", (date_from, date_to))
    by_cashier = query(
        """SELECT u.full_name AS cashier, COUNT(*) AS invoices, SUM(i.total) AS revenue
           FROM invoices i JOIN users u ON u.id=i.cashier_id
           WHERE substr(i.created_at,1,10) BETWEEN ? AND ?
           GROUP BY u.full_name ORDER BY revenue DESC""", (date_from, date_to))
    by_method = query(
        """SELECT payment_method AS label, COUNT(*) AS invoices, SUM(total) AS value
           FROM invoices WHERE substr(created_at,1,10) BETWEEN ? AND ?
           GROUP BY payment_method""", (date_from, date_to))
    stock = query(
        """SELECT p.code, p.name, p.stock_qty, p.reorder_level,
                  COALESCE(SUM(CASE WHEN substr(i.created_at,1,10) BETWEEN ? AND ?
                                    THEN it.qty END),0) AS sold,
                  p.stock_qty*p.unit_price AS stock_value,
                  COALESCE(c.name,'-') AS category
           FROM products p LEFT JOIN invoice_items it ON it.product_id=p.id
           LEFT JOIN invoices i ON i.id=it.invoice_id
           LEFT JOIN categories c ON c.id=p.category_id
           GROUP BY p.id ORDER BY sold DESC""", (date_from, date_to))

    return render_template(
        "reports.html", date_from=date_from, date_to=date_to, preset=preset,
        summary=summary, units=units, by_day=by_day, by_product=by_product,
        by_cat=by_cat, by_cashier=by_cashier, by_method=by_method, stock=stock,
        chart_day=charts.line_chart(by_day, height=210),
        chart_cat=charts.donut([{"label": c["label"], "value": float(c["value"])} for c in by_cat]),
        chart_cashier=charts.bar_chart(
            [{"label": r["cashier"], "value": float(r["revenue"])} for r in by_cashier],
            horizontal=True, height=170, color="#6366f1"),
        chart_product=charts.bar_chart(
            [{"label": r["product"], "value": float(r["revenue"])} for r in by_product[:8]],
            horizontal=True, height=240, color="#0f766e"),
    )


@bp.route("/reports/export.csv")
@roles("admin", "manager")
def export_csv():
    date_from, date_to, preset = _range()
    kind = request.args.get("kind") or "sales"
    buf = io.StringIO()
    w = csv.writer(buf)
    if kind == "inventory":
        w.writerow(["Code", "Product", "Category", "Stock", "Reorder level", "Stock value"])
        for r in query(
            """SELECT p.code,p.name,COALESCE(c.name,'-') AS category,p.stock_qty,
                      p.reorder_level,p.stock_qty*p.unit_price AS value
               FROM products p LEFT JOIN categories c ON c.id=p.category_id ORDER BY p.name"""):
            w.writerow([r["code"], r["name"], r["category"], r["stock_qty"],
                        r["reorder_level"], round(r["value"], 2)])
    elif kind == "products":
        w.writerow(["Product", "Qty sold", "Revenue", "Gross profit"])
        for r in query(
            """SELECT it.product_name AS product, SUM(it.qty) AS qty, SUM(it.line_total) AS revenue,
                      SUM(it.qty*(it.unit_price-p.cost_price)) AS profit
               FROM invoice_items it JOIN invoices i ON i.id=it.invoice_id
               JOIN products p ON p.id=it.product_id
               WHERE substr(i.created_at,1,10) BETWEEN ? AND ?
               GROUP BY it.product_name ORDER BY revenue DESC""", (date_from, date_to)):
            w.writerow([r["product"], r["qty"], round(r["revenue"], 2), round(r["profit"], 2)])
    else:
        w.writerow(["Invoice", "Date", "Customer", "Cashier", "Subtotal", "Discount",
                    "Tax", "Total", "Method"])
        for r in query(
            """SELECT i.*, c.name AS customer, u.full_name AS cashier FROM invoices i
               LEFT JOIN customers c ON c.id=i.customer_id
               LEFT JOIN users u ON u.id=i.cashier_id
               WHERE substr(i.created_at,1,10) BETWEEN ? AND ? ORDER BY i.created_at""",
            (date_from, date_to)):
            w.writerow([r["invoice_no"], r["created_at"][:10], r["customer"] or "Walk-in",
                        r["cashier"], round(r["subtotal"], 2), round(r["discount"], 2),
                        round(r["tax"], 2), round(r["total"], 2), r["payment_method"]])
    return Response(
        buf.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={kind}_report_{date_from}_{date_to}.csv"})


# --------------------------------------------------------------------------
# AI views
# --------------------------------------------------------------------------
@bp.route("/ai")
@login_required
def ai_insights():
    products = query("SELECT id, code, name, stock_qty, reorder_level FROM products "
                     "WHERE status='active' ORDER BY name")
    pid = request.args.get("product") or (products[0]["id"] if products else None)
    horizon = int(request.args.get("horizon") or 14)
    selected = query("SELECT * FROM products WHERE id = ?", (pid,), one=True) if pid else None
    fc = forecast_product(int(pid), horizon=horizon) if pid else None

    plan = reorder_plan()
    history_days = 60
    from ai_engine import daily_series

    hist_dates, hist_ys = daily_series(int(pid), history_days) if pid else ([], [])
    hist_points = [{"label": d.strftime("%d %b"), "value": v} for d, v in zip(hist_dates, hist_ys)]
    fc_points = [{"label": p["weekday"][:3] + " " + p["date"][8:], "value": p["qty"],
                  "low": p["low"], "high": p["high"]} for p in fc["points"]] if fc else []

    bt = backtest([r["id"] for r in products][:25])
    recs = recommend(seed_products=[int(pid)] if pid else None,
                     customer_id=session.get("customer_id"), limit=6)
    rev_fc = revenue_forecast(7)
    basket = query(
        """SELECT a.product_name AS a, b.product_name AS b, COUNT(DISTINCT a.invoice_id) AS n
           FROM invoice_items a JOIN invoice_items b
                ON a.invoice_id=b.invoice_id AND a.product_id<>b.product_id
           GROUP BY a.product_name, b.product_name
           HAVING n >= 3 ORDER BY n DESC LIMIT 12""")
    return render_template(
        "ai.html", products=products, selected=selected, fc=fc, pid=pid, horizon=horizon,
        plan=plan, bt=bt, recs=recs, rev_fc=rev_fc, basket=basket,
        chart_hist=charts.line_chart(hist_points, value_key="value", height=200,
                                     color="#64748b", fill="rgba(100,116,139,0.10)"),
        chart_fc=charts.line_chart(fc_points, value_key="value", band=("low", "high"),
                                   height=220, color="#6366f1") if fc_points else "",
        chart_rev=charts.line_chart(rev_fc, value_key="revenue", label_key="label",
                                    band=("low", "high"), height=190, color="#0f766e"),
    )


@bp.route("/api/forecast/<int:pid>")
@login_required
def api_forecast(pid):
    horizon = int(request.args.get("horizon") or 14)
    return jsonify(forecast_product(pid, horizon=horizon))


@bp.route("/api/recommend")
@login_required
def api_recommend_public():
    return jsonify(recommend(customer_id=session.get("customer_id"), limit=6))


@bp.route("/api/kpi")
@login_required
def api_kpi():
    t = today()
    row = query("""SELECT COALESCE(SUM(total),0) AS revenue, COUNT(*) AS invoices
                   FROM invoices WHERE substr(created_at,1,10)=?""", (t,), one=True)
    return jsonify(date=t, revenue=row["revenue"], invoices=row["invoices"],
                   low_stock=len([p for p in reorder_plan() if p["urgent"]]))
