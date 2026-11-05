"""Measure real response times so Chapter 5 quotes reproducible figures."""
import json
import statistics
import time

from app import app
from ai_engine import forecast_product, recommend, reorder_plan
from db import query

app.config["TESTING"] = True
res = {}

client = app.test_client()
client.post("/login", data={"username": "manager", "password": "Smart@123"})


def bench(url, n=7):
    times = []
    for _ in range(n):
        t0 = time.perf_counter()
        r = client.get(url)
        times.append((time.perf_counter() - t0) * 1000)
        assert r.status_code == 200, (url, r.status_code)
    return {"median_ms": round(statistics.median(times), 1),
            "min_ms": round(min(times), 1), "max_ms": round(max(times), 1)}


for name, url in [
    ("pos", "/billing/pos"),
    ("pos_search", "/billing/pos?q=oil"),
    ("dashboard", "/dashboard"),
    ("inventory", "/inventory"),
    ("reports_30d", "/reports?preset=30"),
    ("reports_365d", "/reports?preset=365"),
    ("ai_page", "/ai"),
    ("api_forecast", "/api/forecast/1"),
    ("products", "/products"),
    ("invoices", "/billing/invoices"),
]:
    res[name] = bench(url)

with app.app_context():
    t0 = time.perf_counter()
    forecast_product(1)
    res["forecast_compute"] = round((time.perf_counter() - t0) * 1000, 1)

    t0 = time.perf_counter()
    recommend(seed_products=[1, 8], customer_id=1)
    res["recommend_compute"] = round((time.perf_counter() - t0) * 1000, 1)

    t0 = time.perf_counter()
    reorder_plan()
    res["reorder_plan_compute"] = round((time.perf_counter() - t0) * 1000, 1)

    res["counts"] = {
        "products": query("SELECT COUNT(*) n FROM products", one=True)["n"],
        "invoices": query("SELECT COUNT(*) n FROM invoices", one=True)["n"],
        "items": query("SELECT COUNT(*) n FROM invoice_items", one=True)["n"],
        "customers": query("SELECT COUNT(*) n FROM customers", one=True)["n"],
        "movements": query("SELECT COUNT(*) n FROM stock_movements", one=True)["n"],
    }

# checkout timing: pick two products that are genuinely in stock
with app.app_context():
    in_stock = query("SELECT id FROM products WHERE stock_qty > 80 AND status='active' LIMIT 2")
p1, p2 = in_stock[0]["id"], in_stock[1]["id"]
checkouts = []
for i in range(5):
    client.post("/billing/clear", data={})
    client.post(f"/billing/add/{p1}", data={"qty": "1"})
    client.post(f"/billing/add/{p2}", data={"qty": "2"})
    t0 = time.perf_counter()
    r = client.post("/billing/checkout", data={"discount": "0", "payment_method": "cash",
                                               "amount_paid": "100000"})
    checkouts.append((time.perf_counter() - t0) * 1000)
    if r.status_code != 200:
        print("checkout status", r.status_code, r.get_data(as_text=True)[:300])
        break
res["checkout"] = {"median_ms": round(statistics.median(checkouts), 1),
                   "min_ms": round(min(checkouts), 1), "max_ms": round(max(checkouts), 1)}
res["checkout_products"] = [p1, p2]

json.dump(res, open("/home/user/sbs/data/performance.json", "w"), indent=1)
print(json.dumps(res, indent=1))
