# Smart Billing System with AI-Based Features

Implementation of the project specified in *Design and Implementation of a Smart Billing
System with AI-Based Features* (Debre Berhan University, College of Computing, Department of
Information System) for **Mesob Supermarket**.

Chapters 1–3 of the project document specify the requirements, the object-oriented analysis
and the design. This repository is the working system those chapters describe: all
twenty-three use cases (UC-01 … UC-23), the layered architecture of Section 3.2, the
relational schema of Section 3.5 and the role-based access control matrix of Section 3.7.

---

## 1. Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python3 seed.py          # build the database and a trading history
python3 app.py           # http://127.0.0.1:5000
```

`seed.py` is optional: without it the application starts with an empty catalogue and every
figure is built from the sales you enter. It exists because the client supplied no dataset.

### Demonstration accounts

| Username | Password | Role | Lands on |
|---|---|---|---|
| `admin` | `Smart@123` | Administrator | Administration home |
| `manager` | `Smart@123` | Manager | Dashboard |
| `cashier` | `Smart@123` | Cashier | Point of sale |
| `customer` | `Smart@123` | Customer | My purchases |

Change these before any real deployment (`Administration → Users & roles`).

---

## 2. What the system does

**Billing (UC-04 … UC-08).** Product search by name, code or category; a basket that
validates against live stock; discount, VAT and change computed on the server
(`/billing/api/totals`) and mirrored in the browser; payment by cash, Telebirr or card;
a printable, thermally-formatted receipt.

**Inventory (UC-09, UC-16 … UC-18).** Every sale decrements stock inside the same
transaction that writes the invoice, and appends a row to `stock_movements`. Reorder points
are not static numbers: they are computed from forecast demand, supplier lead time and the
configured service level.

**Customers and loyalty (UC-10, UC-11).** Customer records, per-customer purchase history,
favourite products and loyalty points credited automatically at checkout.

**Reporting (UC-12 … UC-14).** Daily, weekly, monthly and custom-range sales reports; revenue
by day, category, product and cashier; gross profit per product; inventory status; CSV export
for each report.

**AI (UC-15, UC-23).** Demand forecasting per product with a 90 % prediction interval,
revenue forecasting for the next seven days, replenishment recommendations, and
market-basket product recommendations that also use the signed-in customer's own history.

**Administration (UC-19 … UC-22).** User and role management, system settings (VAT, discount,
lead time, service level, store identity), one-click database backup with download, and an
audit trail of sign-ins, sales, settings changes and backups.

---

## 3. The three models

No pre-trained model and no external dataset is used. All three models are fitted at request
time on the transaction history the system itself has recorded.

### 3.1 Demand forecast

For each product, daily units sold over the last 90 days are fitted with an additive linear
trend by ordinary least squares:

    ŷ(t) = a + b·t

A multiplicative day-of-week factor is estimated from the same series and shrunk 60/40
towards 1.0 to avoid over-fitting on sparse data. The forecast for day *t + h* is

    ŷ(t+h) = max(0, a + b·(t+h)) · f_weekday

with a 90 % prediction interval `± 1.65·σ·√(1 + h/n)`, where σ is the standard deviation of
the residuals.

### 3.2 Reorder point and suggested order

    reorder point = d̄ · L + z · σ · √L
    target stock  = d̄ · (L + 7) + z · σ · √L
    suggested order = max(0, target stock − stock on hand)

`d̄` is recent daily demand, `L` the supplier lead time in days (Settings, default 5) and
`z` the service-level multiplier (90 % → 1.28, 95 % → 1.65, 97.5 % → 1.96, 99 % → 2.33).
Days of cover = `stock / d̄`.

### 3.3 Recommendations

For the products currently in the basket, co-occurrence is counted across invoiced baskets
and scored by lift against the expected co-occurrence under independence. The score is
blended with the customer's own purchase frequency, so the panel distinguishes
"often bought together with items in the basket" from "frequently bought by this customer".

### 3.4 Honest evaluation

`/ai` shows a 14-day hold-out backtest over the 25 best-selling products. Per-product daily
demand is a sparse, noisy series, so item-level MAPE is high (≈68 %, i.e. ≈32 % accuracy);
aggregate revenue forecasting is considerably more accurate because daily aggregation removes
most of the per-item noise. The report discusses this rather than quoting a flattering figure.

---

## 4. Architecture

```
Browser (Jinja2 templates, no CDN, no build step)
   │
Flask application  ── auth · billing · catalog · reports+AI · admin   (blueprints)
   │                    ai_engine.py · charts.py (server-side SVG)
SQLite (WAL)  ── database/schema_mysql.sql for a MySQL deployment
```

* Presentation, application, data-access and database layers are separated exactly as in
  Section 3.2; each blueprint is one subsystem of Section 3.3.
* Charts are rendered as SVG by `charts.py`. A supermarket counter may have no internet
  connection, so no charting library, font or script is loaded from a CDN.
* SQLite keeps deployment to a single file, which is what makes UC-22 (backup) a file copy.
  `database/schema_mysql.sql` provides the same schema for MySQL 8.0 with foreign keys,
  check constraints and reporting views.

## 5. Files

```
app.py              application factory, error handlers, template globals
db.py               schema (SQLite), connection handling, helpers
auth.py             UC-01 … UC-03
views_billing.py    UC-04 … UC-08
views_catalog.py    UC-09 … UC-11, UC-16 … UC-18
views_reports.py    UC-12 … UC-15, UC-23, dashboards, CSV export
views_admin.py      UC-19 … UC-22, audit log
ai_engine.py        the three models
charts.py           server-side SVG line / bar / donut charts
seed.py             synthetic trading history (no client data was supplied)
measure.py          collects the figures quoted in the report
perf_measure.py     response-time benchmark
test_routes.py      41 automated route and permission checks
database/schema_mysql.sql   MySQL 8.0 schema + views
templates/          24 Jinja2 templates
```

## 6. Testing

```bash
python3 test_routes.py     # 41 checks, 0 failures
python3 perf_measure.py    # writes data/performance.json
python3 measure.py         # writes data/metrics.json
```

`test_routes.py` covers every route for every role, including the negative cases: a wrong
password must return 401, and a cashier requesting `/admin/users` must receive 403 rather
than a redirect. Access control is enforced by the `@roles()` decorator on the server, not
by hiding menu items.

## 7. Known limitations

* Single-node deployment; no offline-first synchronisation between branches.
* Payments are recorded, not processed — there is no gateway integration (as stated in the
  limitations of the project document).
* Forecasting is statistical, not a trained machine-learning model; the change case in
  Table 27 (upgrade to a learned model) remains open and the code isolates the model behind
  `ai_engine.forecast_product` to make that swap local.
* Tax is a single configurable rate; per-product tax classes are not modelled.
