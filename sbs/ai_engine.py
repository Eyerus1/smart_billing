"""AI engine: demand forecasting, reorder suggestions, product recommendation.

Three models, all trained on the transaction history stored by the billing
module (no external dataset, no pre-loaded initial data):

1. Demand forecast  - additive linear trend + multiplicative day-of-week
   seasonality, fitted per product by ordinary least squares.
2. Reorder point    - lead-time demand plus a safety buffer derived from the
   residual standard deviation of the fitted model (service-level z-score).
3. Recommendations  - market-basket co-occurrence scored with lift, blended
   with the customer's own purchase history.
"""
import math
from datetime import datetime, timedelta

from db import query

Z_SCORE = {"90": 1.28, "95": 1.65, "97.5": 1.96, "99": 2.33}


def _linreg(ys):
    """Return (slope, intercept) of y on time index by least squares."""
    n = len(ys)
    if n < 2:
        return 0.0, (ys[0] if ys else 0.0)
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    denom = sum((x - mx) ** 2 for x in range(n))
    if denom == 0:
        return 0.0, my
    slope = sum((x - mx) * (y - my) for x, y in enumerate(ys)) / denom
    return slope, my - slope * mx


def _std(values):
    n = len(values)
    if n < 2:
        return 0.0
    m = sum(values) / n
    return math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1))


def daily_series(product_id, days=90):
    """Daily units sold for one product, zero-filled, oldest first."""
    start = datetime.now() - timedelta(days=days - 1)
    rows = query(
        """SELECT substr(i.created_at,1,10) AS d, SUM(it.qty) AS q
           FROM invoice_items it JOIN invoices i ON i.id = it.invoice_id
           WHERE it.product_id = ? AND i.status = 'completed' AND i.created_at >= ?
           GROUP BY d""",
        (product_id, start.strftime("%Y-%m-%d")),
    )
    seen = {r["d"]: float(r["q"] or 0) for r in rows}
    dates = [start + timedelta(days=k) for k in range(days)]
    return dates, [seen.get(d.strftime("%Y-%m-%d"), 0.0) for d in dates]


def _weekday_factors(dates, ys):
    sums = [0.0] * 7
    counts = [0] * 7
    for d, y in zip(dates, ys):
        sums[d.weekday()] += y
        counts[d.weekday()] += 1
    mean = (sum(ys) / len(ys)) if ys else 0.0
    if mean <= 0:
        return [1.0] * 7
    factors = []
    for i in range(7):
        raw = (sums[i] / counts[i]) / mean if counts[i] else 1.0
        raw = min(2.0, max(0.4, raw))
        factors.append(0.6 * raw + 0.4)  # shrink towards 1.0 (no seasonality)
    return factors


def forecast_product(product_id, horizon=14, history=90):
    """Point forecast plus 90% prediction interval for one product."""
    dates, ys = daily_series(product_id, history)
    n = len(ys)
    slope, intercept = _linreg(ys)
    factors = _weekday_factors(dates, ys)
    fitted = [intercept + slope * i for i in range(n)]
    residuals = [y - f for y, f in zip(ys, fitted)]
    sigma = _std(residuals)

    points = []
    for i in range(1, horizon + 1):
        d = dates[-1] + timedelta(days=i)
        trend = max(0.0, intercept + slope * (n - 1 + i))
        qty = trend * factors[d.weekday()]
        band = 1.65 * sigma * math.sqrt(1 + i / max(n, 1))
        points.append(
            {
                "date": d.strftime("%Y-%m-%d"),
                "weekday": d.strftime("%a"),
                "qty": round(qty, 1),
                "low": round(max(0.0, qty - band), 1),
                "high": round(qty + band, 1),
            }
        )

    avg = sum(ys) / n if n else 0.0
    recent = sum(ys[-14:]) / 14 if n >= 14 else avg
    trend_pct = ((recent - avg) / avg * 100.0) if avg > 0 else 0.0
    return {
        "points": points,
        "avg_daily": round(avg, 2),
        "recent_daily": round(recent, 2),
        "trend_pct": round(trend_pct, 1),
        "slope": round(slope, 4),
        "sigma": round(sigma, 2),
        "confidence": round(max(0.0, min(0.99, 1 - sigma / avg)) * 100, 1) if avg > 0 else 0.0,
    }


def backtest(product_ids, history=120, test_days=14):
    """Hold-out validation: fit on the first part, score the last 14 days."""
    actual, predicted = [], []
    for pid in product_ids:
        dates, ys = daily_series(pid, history)
        if len(ys) < 30 or sum(ys) < 10:
            continue
        train = ys[:-test_days]
        if sum(train) <= 0:
            continue
        slope, intercept = _linreg(train)
        factors = _weekday_factors(dates[:-test_days], train)
        for k in range(test_days):
            idx = len(train) + k
            trend = max(0.0, intercept + slope * idx)
            predicted.append(trend * factors[dates[idx].weekday()])
            actual.append(ys[idx])
    if not actual:
        return {"mape": None, "rmse": None, "n": 0}
    errs = [(abs(a - p) / a) for a, p in zip(actual, predicted) if a > 0]
    mape = sum(errs) / len(errs) * 100 if errs else None
    rmse = math.sqrt(sum((a - p) ** 2 for a, p in zip(actual, predicted)) / len(actual))
    return {
        "mape": round(mape, 1) if mape is not None else None,
        "rmse": round(rmse, 2),
        "n": len(actual),
        "accuracy": round(100 - mape, 1) if mape is not None else None,
    }


def reorder_plan(horizon_days=14):
    """Products ranked by urgency: forecast demand vs stock on hand."""
    lead = 5
    row = query("SELECT value FROM settings WHERE key='lead_time_days'", one=True)
    if row and str(row["value"]).isdigit():
        lead = int(row["value"])
    zrow = query("SELECT value FROM settings WHERE key='service_level'", one=True)
    z = Z_SCORE.get(str(zrow["value"]), 1.65) if zrow else 1.65

    products = query(
        "SELECT p.*, c.name AS category FROM products p "
        "LEFT JOIN categories c ON c.id = p.category_id WHERE p.status='active'"
    )
    plan = []
    for p in products:
        f = forecast_product(p["id"], horizon=horizon_days, history=90)
        daily = f["recent_daily"] or f["avg_daily"]
        safety = z * f["sigma"] * math.sqrt(max(lead, 1))
        reorder_point = daily * lead + safety
        target = daily * (lead + 7) + safety
        suggested = max(0.0, target - p["stock_qty"])
        cover = (p["stock_qty"] / daily) if daily > 0 else 999
        plan.append(
            {
                "id": p["id"],
                "code": p["code"],
                "name": p["name"],
                "category": p["category"],
                "stock_qty": p["stock_qty"],
                "reorder_level": p["reorder_level"],
                "daily_demand": round(daily, 2),
                "reorder_point": round(reorder_point, 1),
                "days_of_cover": round(cover, 1) if cover < 900 else None,
                "suggested_order": int(math.ceil(suggested)),
                "urgent": p["stock_qty"] <= reorder_point,
            }
        )
    plan.sort(key=lambda r: (not r["urgent"], r["days_of_cover"] if r["days_of_cover"] is not None else 999))
    return plan


def recommend(seed_products=None, customer_id=None, limit=5, days=180):
    """Rank products by lift against the basket / the customer's history."""
    seed_products = [int(p) for p in (seed_products or [])]
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    totals = query(
        """SELECT it.product_id AS pid, COUNT(DISTINCT it.invoice_id) AS n
           FROM invoice_items it JOIN invoices i ON i.id = it.invoice_id
           WHERE i.status='completed' AND i.created_at >= ?
           GROUP BY it.product_id""",
        (since,),
    )
    n_by_product = {r["pid"]: r["n"] for r in totals}
    inv_row = query(
        "SELECT COUNT(DISTINCT id) AS n FROM invoices WHERE status='completed' AND created_at >= ?",
        (since,),
        one=True,
    )
    n_invoices = max(1, inv_row["n"] or 1)
    if not n_by_product:
        return []

    support_a = {}
    if seed_products:
        rows = query(
            """SELECT a.product_id AS pa, b.product_id AS pb, COUNT(DISTINCT a.invoice_id) AS n
               FROM invoice_items a JOIN invoice_items b
                    ON a.invoice_id = b.invoice_id AND a.product_id <> b.product_id
               JOIN invoices i ON i.id = a.invoice_id
               WHERE i.status='completed' AND i.created_at >= ?
                 AND a.product_id IN ({})
               GROUP BY pa, pb""".format(",".join("?" * len(seed_products))),
            tuple([since] + seed_products),
        )
        for r in rows:
            support_a[r["pb"]] = support_a.get(r["pb"], 0) + r["n"]

    history_weight = {}
    if customer_id:
        rows = query(
            """SELECT it.product_id AS pid, SUM(it.qty) AS q
               FROM invoice_items it JOIN invoices i ON i.id = it.invoice_id
               WHERE i.customer_id = ? AND i.status='completed'
               GROUP BY it.product_id""",
            (customer_id,),
        )
        history_weight = {r["pid"]: float(r["q"] or 0) for r in rows}
    total_history = sum(history_weight.values()) or 1.0

    scored = []
    for pid, n_b in n_by_product.items():
        if pid in seed_products:
            continue
        expected = (n_by_product.get(pid, 0) / n_invoices) if seed_products else 1.0
        if seed_products:
            co = support_a.get(pid, 0)
            if co == 0:
                continue
            lift = (co / n_invoices) / max(expected * (max(len(seed_products), 1) / 6.0), 1e-6)
        else:
            lift = 1.0
        hist = history_weight.get(pid, 0.0) / total_history
        score = lift * (1.0 + 3.0 * hist)
        scored.append((score, lift, hist, pid))

    scored.sort(reverse=True)
    picked = scored[:limit]
    if not picked:
        rows = query(
            """SELECT it.product_id AS pid, SUM(it.qty) AS q
               FROM invoice_items it JOIN invoices i ON i.id = it.invoice_id
               WHERE i.status='completed' AND i.created_at >= ?
               GROUP BY it.product_id ORDER BY q DESC LIMIT ?""",
            (since, limit),
        )
        picked = [(1.0, 1.0, 0.0, r["pid"]) for r in rows]

    out = []
    for score, lift, hist, pid in picked:
        p = query(
            "SELECT p.*, c.name AS category FROM products p "
            "LEFT JOIN categories c ON c.id = p.category_id WHERE p.id = ?",
            (pid,),
            one=True,
        )
        if not p or p["status"] != "active":
            continue
        if hist >= 0.15:
            reason = "Frequently bought by this customer"
        elif lift >= 1.2:
            reason = "Often bought together with items in the basket"
        else:
            reason = "Popular item in the same category"
        out.append(
            {
                "id": p["id"],
                "name": p["name"],
                "code": p["code"],
                "price": p["unit_price"],
                "stock_qty": p["stock_qty"],
                "category": p["category"],
                "score": round(score, 2),
                "lift": round(lift, 2),
                "reason": reason,
            }
        )
    return out


def daily_revenue_series(days=60):
    start = datetime.now() - timedelta(days=days - 1)
    rows = query(
        """SELECT substr(created_at,1,10) AS d, SUM(total) AS rev, COUNT(*) AS n
           FROM invoices WHERE status='completed' AND created_at >= ?
           GROUP BY d ORDER BY d""",
        (start.strftime("%Y-%m-%d"),),
    )
    seen = {r["d"]: r for r in rows}
    out = []
    for k in range(days):
        d = start + timedelta(days=k)
        key = d.strftime("%Y-%m-%d")
        r = seen.get(key)
        out.append(
            {
                "date": key,
                "label": d.strftime("%d %b"),
                "revenue": round(float(r["rev"]), 2) if r else 0.0,
                "invoices": int(r["n"]) if r else 0,
            }
        )
    return out


def revenue_forecast(horizon=7):
    """Aggregate revenue forecast (same model, applied to total daily sales)."""
    series = daily_revenue_series(120)
    ys = [s["revenue"] for s in series]
    dates = [datetime.strptime(s["date"], "%Y-%m-%d") for s in series]
    slope, intercept = _linreg(ys)
    factors = _weekday_factors(dates, ys)
    n = len(ys)
    sigma = _std([y - (intercept + slope * i) for i, y in enumerate(ys)])
    out = []
    for i in range(1, horizon + 1):
        d = dates[-1] + timedelta(days=i)
        trend = max(0.0, intercept + slope * (n - 1 + i))
        val = trend * factors[d.weekday()]
        out.append(
            {
                "date": d.strftime("%Y-%m-%d"),
                "label": d.strftime("%a %d %b"),
                "revenue": round(val, 2),
                "low": round(max(0.0, val - 1.65 * sigma), 2),
                "high": round(val + 1.65 * sigma, 2),
            }
        )
    return out
