"""Render the figures used in the implementation report and README.

Charts are produced from the live database, not from hand-typed numbers.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from app import app
from ai_engine import daily_revenue_series, forecast_product, reorder_plan
from db import query

OUT = "/home/user/figs"
os.makedirs(OUT, exist_ok=True)

INK = "#111827"
MUTED = "#6b7280"
BRAND = "#0f766e"
ACCENT = "#6366f1"
AMBER = "#b45309"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10.5,
    "axes.edgecolor": "#dfe3e8",
    "axes.labelcolor": MUTED,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.titlecolor": INK,
    "figure.dpi": 160,
    "savefig.dpi": 160,
})


def style(ax, title, sub=None):
    ax.set_title(title, loc="left", pad=14)
    if sub:
        ax.text(0, 1.02, sub, transform=ax.transAxes, color=MUTED, fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#eef0f3", linewidth=0.9)
    ax.set_axisbelow(True)


with app.app_context():
    # ---- Fig 1: revenue, last 30 days -----------------------------------
    series = daily_revenue_series(30)
    fig, ax = plt.subplots(figsize=(7.6, 3.0))
    xs = range(len(series))
    ys = [s["revenue"] for s in series]
    ax.plot(xs, ys, color=BRAND, linewidth=2.0)
    ax.fill_between(xs, ys, color=BRAND, alpha=0.10)
    ax.plot([len(ys) - 1], [ys[-1]], "o", color=BRAND, markersize=5)
    step = 4
    ax.set_xticks(list(xs)[::step])
    ax.set_xticklabels([series[i]["date"][5:] for i in list(xs)[::step]], fontsize=9)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v/1000:,.0f}k"))
    style(ax, "Daily revenue — last 30 days", "ETB, from completed invoices")
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig1_revenue.png", bbox_inches="tight")
    plt.close(fig)

    # ---- Fig 2: forecast with prediction interval ------------------------
    pid = query("SELECT id, name FROM products ORDER BY id LIMIT 1", one=True)
    fc = forecast_product(pid["id"], horizon=14)
    fig, ax = plt.subplots(figsize=(7.6, 3.1))
    xs = range(len(fc["points"]))
    q = [p["qty"] for p in fc["points"]]
    lo = [p["low"] for p in fc["points"]]
    hi = [p["high"] for p in fc["points"]]
    ax.plot(xs, q, color=ACCENT, linewidth=2.0, marker="o", markersize=3.5)
    ax.fill_between(xs, lo, hi, color=ACCENT, alpha=0.16, label="90% prediction interval")
    ax.set_xticks(list(xs))
    ax.set_xticklabels([p["weekday"][:3] for p in fc["points"]], fontsize=9)
    ax.set_ylabel("units / day")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    style(ax, f"Demand forecast — {pid['name']}, next 14 days",
          f"trend + weekday seasonality · σ = {fc['sigma']} · confidence {fc['confidence']}%")
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig2_forecast.png", bbox_inches="tight")
    plt.close(fig)

    # ---- Fig 3: revenue by category -------------------------------------
    cats = query("""SELECT COALESCE(c.name,'Uncategorised') label, SUM(it.line_total) value
                    FROM invoice_items it JOIN products p ON p.id=it.product_id
                    LEFT JOIN categories c ON c.id=p.category_id
                    GROUP BY label ORDER BY value DESC""")
    labels = [c["label"] for c in cats]
    vals = [float(c["value"]) for c in cats]
    palette = ["#0f766e", "#14b8a6", "#0ea5e9", "#6366f1", "#8b5cf6",
               "#ec4899", "#f59e0b", "#84cc16", "#ef4444"]
    fig, ax = plt.subplots(figsize=(7.6, 3.3))
    bars = ax.barh(labels[::-1], vals[::-1], color=palette[:len(labels)][::-1], height=0.66)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v/1000:,.0f}k"))
    for b, v in zip(bars, vals[::-1]):
        ax.text(b.get_width() * 1.01, b.get_y() + b.get_height() / 2,
                f"{v/1000:,.0f}k", va="center", fontsize=8.5, color=MUTED)
    ax.set_xlim(0, max(vals) * 1.12)
    style(ax, "Revenue by product category", "ETB, all recorded transactions")
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig3_categories.png", bbox_inches="tight")
    plt.close(fig)

    # ---- Fig 4: stock vs forecast-driven reorder point -------------------
    plan = reorder_plan()[:9]
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    xs = range(len(plan))
    stock = [p["stock_qty"] for p in plan]
    rop = [p["reorder_point"] for p in plan]
    ax.bar([x - 0.2 for x in xs], stock, width=0.4, color=BRAND, label="stock on hand")
    ax.bar([x + 0.2 for x in xs], rop, width=0.4, color="#f59e0b",
           label="forecast reorder point")
    ax.set_xticks(list(xs))
    ax.set_xticklabels([p["name"].split("(")[0][:14] for p in plan], rotation=22,
                       ha="right", fontsize=8.6)
    ax.legend(frameon=False, fontsize=9)
    style(ax, "Stock on hand vs forecast-driven reorder point",
          "most urgent products — bars crossing means replenish now")
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig4_reorder.png", bbox_inches="tight")
    plt.close(fig)

    # ---- Fig 5: payment mix ---------------------------------------------
    pay = query("SELECT payment_method m, SUM(total) v FROM invoices GROUP BY m ORDER BY v DESC")
    fig, ax = plt.subplots(figsize=(3.9, 2.9))
    vals = [float(r["v"]) for r in pay]
    ax.pie(vals, labels=[r["m"] for r in pay], autopct="%1.1f%%",
           colors=["#0f766e", "#14b8a6", "#6366f1"], startangle=90,
           wedgeprops={"width": 0.42, "edgecolor": "white"},
           textprops={"fontsize": 9, "color": INK})
    ax.set_title("Payment method mix", loc="left", pad=12)
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig5_payments.png", bbox_inches="tight")
    plt.close(fig)

    # ---- Fig 6: hourly transaction load ---------------------------------
    hours = query("""SELECT CAST(substr(created_at,12,2) AS INTEGER) h, COUNT(*) n
                     FROM invoices GROUP BY h ORDER BY h""")
    fig, ax = plt.subplots(figsize=(7.6, 2.8))
    ax.bar([r["h"] for r in hours], [r["n"] for r in hours], color=ACCENT, width=0.68)
    ax.set_xlabel("hour of day")
    ax.set_ylabel("invoices")
    style(ax, "Transaction load by hour", "peak-hour sizing evidence for the performance requirement")
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig6_hours.png", bbox_inches="tight")
    plt.close(fig)

print("wrote", sorted(os.listdir(OUT)))
