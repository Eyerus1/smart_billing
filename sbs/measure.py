"""Measure the running system so the report quotes real, reproducible numbers."""
import json
import statistics

from ai_engine import backtest, forecast_product, recommend, reorder_plan
from app import app
from db import query

app.config["TESTING"]=True
with app.app_context():
  out = {}

  out["products"] = query("SELECT COUNT(*) n FROM products", one=True)["n"]
  out["categories"] = query("SELECT COUNT(*) n FROM categories", one=True)["n"]
  out["customers"] = query("SELECT COUNT(*) n FROM customers", one=True)["n"]
  out["users"] = query("SELECT COUNT(*) n FROM users", one=True)["n"]
  out["invoices"] = query("SELECT COUNT(*) n FROM invoices", one=True)["n"]
  out["items"] = query("SELECT COUNT(*) n FROM invoice_items", one=True)["n"]
  out["revenue"] = query("SELECT COALESCE(SUM(total),0) v FROM invoices", one=True)["v"]
  out["avg_basket"] = query("SELECT COALESCE(AVG(total),0) v FROM invoices", one=True)["v"]
  out["first_day"] = query("SELECT MIN(substr(created_at,1,10)) d FROM invoices", one=True)["d"]
  out["last_day"] = query("SELECT MAX(substr(created_at,1,10)) d FROM invoices", one=True)["d"]
  out["stock_value"] = query("SELECT COALESCE(SUM(stock_qty*unit_price),0) v FROM products", one=True)["v"]
  out["units"] = query("SELECT COALESCE(SUM(qty),0) v FROM invoice_items", one=True)["v"]
  out["gross_profit"] = query(
      """SELECT COALESCE(SUM(it.qty*(it.unit_price-p.cost_price)),0) v
         FROM invoice_items it JOIN products p ON p.id=it.product_id""", one=True)["v"]
  out["top_products"] = [
      dict(r) for r in query(
          """SELECT it.product_name name, SUM(it.qty) qty, SUM(it.line_total) revenue
             FROM invoice_items it GROUP BY it.product_name ORDER BY revenue DESC LIMIT 5""")]
  out["by_method"] = [
      dict(r) for r in query(
          "SELECT payment_method m, COUNT(*) n, SUM(total) v FROM invoices GROUP BY m")]
  out["low_stock"] = len([p for p in reorder_plan() if p["urgent"]])
  out["plan_top"] = reorder_plan()[:6]
  out["backtest"] = backtest([r["id"] for r in query(
      "SELECT id FROM products ORDER BY id LIMIT 25")])
  out["forecast_sample"] = forecast_product(1, horizon=7)
  out["recs"] = recommend(seed_products=[1, 8], customer_id=1, limit=5)

  # basket statistics: line items per invoice
  per = [r["n"] for r in query(
      "SELECT COUNT(*) n FROM invoice_items GROUP BY invoice_id")]
  out["lines_per_invoice_mean"] = round(statistics.mean(per), 2)
  out["lines_per_invoice_max"] = max(per)
  out["peak_day"] = dict(query(
      """SELECT substr(created_at,1,10) d, SUM(total) v FROM invoices
         GROUP BY d ORDER BY v DESC LIMIT 1""", one=True))

  print(json.dumps(out, indent=1, default=str))
  json.dump(out, open("/home/user/sbs/data/metrics.json", "w"), indent=1, default=str)
