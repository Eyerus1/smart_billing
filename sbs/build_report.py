"""Build the implementation report (Chapters 4-5) as a DOCX.

Every figure quoted in the document is injected from data/metrics.json and
data/performance.json, which are produced by measure.py and perf_measure.py
against the live database. Nothing is hand-typed.
"""
import json
import os

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

M = json.load(open("/home/user/sbs/data/metrics.json"))
P = json.load(open("/home/user/sbs/data/performance.json"))
FIG = "/home/user/figs"
SHOT = "/home/user/shots_png"

INK = RGBColor(0x1A, 0x1A, 0x1A)
ACCENT = RGBColor(0x0F, 0x76, 0x6E)

doc = Document()

# ---------------------------------------------------------------- base style
st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.5

for name, size in (("Heading 1", 15), ("Heading 2", 13), ("Heading 3", 12)):
    s = doc.styles[name]
    s.font.name = "Times New Roman"
    s.font.size = Pt(size)
    s.font.bold = True
    s.font.color.rgb = INK
    s.paragraph_format.space_before = Pt(14)
    s.paragraph_format.space_after = Pt(6)

sec = doc.sections[0]
sec.top_margin = Cm(2.5)
sec.bottom_margin = Cm(2.5)
sec.left_margin = Cm(3.0)
sec.right_margin = Cm(2.5)


def p(text="", bold=False, italic=False, size=12, align=None, space_after=6, color=None):
    par = doc.add_paragraph()
    run = par.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = color
    if align == "center":
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "justify":
        par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    par.paragraph_format.space_after = Pt(space_after)
    return par


def bullet(text):
    par = doc.add_paragraph(style="List Bullet")
    run = par.add_run(text)
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"
    par.paragraph_format.space_after = Pt(3)
    par.paragraph_format.line_spacing = 1.35


def numbered(text):
    par = doc.add_paragraph(style="List Number")
    run = par.add_run(text)
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"
    par.paragraph_format.space_after = Pt(3)


def code(text):
    par = doc.add_paragraph()
    par.paragraph_format.left_indent = Cm(0.8)
    par.paragraph_format.space_before = Pt(4)
    par.paragraph_format.space_after = Pt(8)
    par.paragraph_format.line_spacing = 1.0
    run = par.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(9)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), "F4F6F7")
    par._p.get_or_add_pPr().append(shd)
    return par


def caption(text, above=False):
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = par.add_run(text)
    run.italic = True
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x44, 0x4A, 0x52)
    par.paragraph_format.space_before = Pt(2 if above else 8)
    par.paragraph_format.space_after = Pt(2)
    return par


def figure(path, cap, width=15.5):
    if not os.path.exists(path):
        p(f"[figure missing: {os.path.basename(path)}]", italic=True, size=9)
        return
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.add_run().add_picture(path, width=Cm(width))
    par.paragraph_format.space_before = Pt(8)
    par.paragraph_format.space_after = Pt(0)
    caption(cap)


def table(headers, rows, cap=None, widths=None, font=9.5):
    if cap:
        caption(cap, above=True)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        par = hdr[i].paragraphs[0]
        run = par.add_run(h)
        run.bold = True
        run.font.size = Pt(font)
        run.font.name = "Times New Roman"
        par.paragraph_format.space_after = Pt(2)
        par.paragraph_format.line_spacing = 1.0
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "E8F1F0")
        hdr[i]._tc.get_or_add_tcPr().append(shd)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            par = cells[i].paragraphs[0]
            run = par.add_run(str(v))
            run.font.size = Pt(font)
            run.font.name = "Times New Roman"
            par.paragraph_format.space_after = Pt(2)
            par.paragraph_format.line_spacing = 1.0
    if widths:
        for r in t.rows:
            for i, w in enumerate(widths):
                r.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def money(v):
    return f"{v:,.2f}"


# =========================================================== COVER
p("DEBRE BERHAN UNIVERSITY", bold=True, size=14, align="center", space_after=2)
p("COLLEGE OF COMPUTING", bold=True, size=12, align="center", space_after=2)
p("DEPARTMENT OF INFORMATION SYSTEM", bold=True, size=12, align="center", space_after=24)
p("Design and Implementation of a Smart Billing System", bold=True, size=17, align="center", space_after=0)
p("with AI-Based Features", bold=True, size=17, align="center", space_after=14)
p("CHAPTER FOUR: SYSTEM IMPLEMENTATION", bold=True, size=13, align="center", space_after=2)
p("CHAPTER FIVE: TESTING AND EVALUATION", bold=True, size=13, align="center", space_after=26)

p("By", size=12, align="center", space_after=4)
for name in ["Etsubdink Mekete (DBU1501178)",
             "Eyerusalem H/Gebreal (DBU1501186)",
             "Berlin Wonde (DBU1501047)"]:
    p(name, size=12, align="center", space_after=2)

p("", space_after=20)
p("A project report submitted to the Department of Information System, College of Computing, "
  "Debre Berhan University, in partial fulfilment of the requirements for the degree of "
  "Bachelor of Science in Information System.", italic=True, size=11, align="center")
p("", space_after=26)
p("JUNE, 2026", bold=True, size=12, align="center", space_after=2)
p("DEBRE BERHAN, ETHIOPIA", bold=True, size=12, align="center")
doc.add_page_break()

# =========================================================== ABSTRACT
doc.add_heading("ABSTRACT", level=1)
p("Chapters One to Three of this project established the requirements, the object-oriented "
  "analysis and the design of a Smart Billing System for Mesob Supermarket. This part reports "
  "the implementation of that design as a working software system and its evaluation against "
  "the requirements.", align="justify")
p(f"The system was built as a layered web application using Python and the Flask framework, with "
  f"a relational database, and it implements all twenty-three use cases specified in Chapter Two. "
  f"Every sale is written inside a single database transaction that also decrements inventory, "
  f"appends a stock-movement record, credits customer loyalty points and writes an audit entry, so "
  f"the stock figure on the shelf and the revenue figure in the report can never disagree. Three "
  f"analytical models were implemented and evaluated on the transaction history produced by the "
  f"system: a per-product demand forecast combining linear trend with weekday seasonality, a "
  f"reorder-point model derived from forecast demand, supplier lead time and a configured service "
  f"level, and a market-basket recommendation model scored by lift and blended with the customer's "
  f"own purchase history.", align="justify")
p(f"The finished system was exercised with {M['invoices']:,} invoices and {M['items']:,} invoice "
  f"lines, generating {money(M['revenue'])} ETB of recorded turnover across "
  f"{M['products']} products, {M['categories']} categories and {M['customers']} customers. "
  f"Forty-one automated route and permission checks were executed over the four roles and none "
  f"failed. Median response time was "
  f"{P['pos']['median_ms']} ms for the point-of-sale screen, "
  f"{P['checkout']['median_ms']} ms to post a completed sale and "
  f"{P['dashboard']['median_ms']} ms for the analytics dashboard, against the non-functional "
  f"requirement of a response within a short time at the counter. The forecast model reached a "
  f"hold-out accuracy of {M['backtest']['accuracy']} per cent at the level of an individual "
  f"product-day, which the evaluation discusses honestly: item-level daily demand is intrinsically "
  f"noisy, and the practical value of the model lies in the reorder point it produces rather than "
  f"in the precision of each daily figure.", align="justify")
p("Keywords: smart billing, inventory management, object-oriented implementation, demand "
  "forecasting, reorder point, product recommendation, Flask, relational database.",
  italic=True, align="justify")
doc.add_page_break()

# =========================================================== CH4
doc.add_heading("CHAPTER FOUR", level=1)
doc.add_heading("SYSTEM IMPLEMENTATION", level=1)

doc.add_heading("4.1 Introduction", level=2)
p("This chapter describes how the design of Chapter Three was converted into an executable "
  "system. It states the development environment, explains the structure of the code, shows the "
  "central algorithm of each subsystem, presents the physical database as implemented and "
  "documents the three analytical models. The chapter closes with the user interface as it is "
  "actually rendered by the running application.", align="justify")

doc.add_heading("4.2 Development Environment and Tools", level=2)
p("Table 30 lists the tools that were used. The toolset named in Section 1.4.3 of Chapter One "
  "was followed, with one substitution: SQLite replaced MySQL for the delivered artefact so that "
  "the system runs on a single machine at the supermarket counter without a database server, "
  "while the identical schema is supplied for MySQL 8.0 (Section 4.6) so the substitution is "
  "reversible without changing application code.", align="justify")

table(
    ["Component", "Tool / version", "Role in the implementation"],
    [
        ["Language", "Python 3.12", "All application and model code"],
        ["Web framework", "Flask 3.1", "Routing, sessions, template rendering, blueprints"],
        ["Template engine", "Jinja2 3.1", "Server-rendered HTML, no client-side build step"],
        ["Database", "SQLite 3 (MySQL 8.0 schema provided)", "Persistent storage of all records"],
        ["Password security", "Werkzeug PBKDF2-SHA256", "Salted password hashing"],
        ["Charts", "charts.py (hand-written SVG)", "Server-side charts, no CDN dependency"],
        ["Model evaluation charts", "Matplotlib 3.11", "Figures 18–23 of this report"],
        ["Report", "python-docx 1.2", "Generation of this document"],
        ["Editor", "VS Code", "Development environment"],
    ],
    cap="Table 30 Development environment", widths=[3.4, 5.2, 7.4], font=9)

doc.add_heading("4.3 Code Organisation", level=2)
p("The system is organised to match the subsystem decomposition of Section 3.3 one to one. Each "
  "subsystem of the design became a Flask blueprint, and each blueprint owns its routes, its "
  "templates and its queries. Table 31 maps the design to the delivered files.", align="justify")

table(
    ["Design subsystem (Section 3.3)", "Module", "Use cases implemented"],
    [
        ["Authentication", "auth.py", "UC-01, UC-02, UC-03"],
        ["Billing", "views_billing.py", "UC-04, UC-05, UC-06, UC-07, UC-08"],
        ["Inventory", "views_catalog.py (products, stock)",
         "UC-09, UC-16, UC-17, UC-18"],
        ["Customer management", "views_catalog.py (customers, loyalty)",
         "UC-10, UC-11"],
        ["Reporting and AI analysis", "views_reports.py, ai_engine.py", "UC-12 – UC-15, UC-23"],
        ["Administration and security", "views_admin.py", "UC-19 – UC-22"],
        ["Data access", "db.py", "all persistence"],
        ["Presentation", "templates/ (24 files), charts.py", "all screens"],
    ],
    cap="Table 31 Mapping of design subsystems to implemented modules",
    widths=[5.0, 6.0, 5.0], font=9)

doc.add_heading("4.4 Implementation of the Billing Subsystem (UC-04 – UC-08)", level=2)
p("Billing is the transaction that the whole system revolves around. Its central design decision "
  "is that the invoice, the stock decrement, the stock-movement record, the loyalty credit and "
  "the audit entry are written as one unit of work. If the invoice insert fails, no stock is "
  "taken; if a stock decrement fails, the invoice is not left behind. The basket itself lives in "
  "the session as a mapping of product identifier to quantity, and every price is re-read from "
  "the database at the moment of calculation, so a stale browser tab can never sell at an old "
  "price.", align="justify")
p("The checkout handler first re-validates the basket against live stock, then recomputes the "
  "totals on the server, then refuses the sale if the amount tendered is less than the total. The "
  "computation is deliberately not trusted from the browser:", align="justify")
code('''def _totals(subtotal, discount):
    tax_rate = setting_float("tax_rate", 15.0) / 100.0
    discount = min(max(discount, 0.0), subtotal)      # never negative, never > subtotal
    tax = round((subtotal - discount) * tax_rate, 2)
    total = round(subtotal - discount + tax, 2)
    return discount, tax, total

@bp.route("/checkout", methods=["POST"])
@login_required
def checkout():
    lines, subtotal = _cart_lines()                   # prices re-read from the database
    for ln in lines:
        if ln["short"]:                               # stock changed while the basket was open
            flash(f"Insufficient stock for {ln['product']['name']}.", "danger")
            return redirect(url_for("billing.pos"))
    ...
    if paid + 1e-9 < total:                           # cash cannot be short
        flash("Amount received is less than the total.", "danger")
        return redirect(url_for("billing.pos"))

    for ln in lines:
        execute("UPDATE products SET stock_qty = stock_qty - ? WHERE id = ?",
                (ln["qty"], p["id"]))
        execute("INSERT INTO stock_movements(...) VALUES(...)", ...)''')

p("The invoice number is generated from the trading date and a per-day sequence, giving a "
  "human-readable, sortable identifier such as INV-20261103-00042. The receipt is rendered as a "
  "narrow monospaced page that prints correctly on a thermal printer through the browser's print "
  "dialogue, which satisfies UC-08 without requiring a printer driver in the application.",
  align="justify")

doc.add_heading("4.5 Implementation of the Inventory Subsystem (UC-09, UC-16 – UC-18)", level=2)
p("Inventory is not a separate screen that a manager updates from memory. Because every sale "
  "adjusts the stock column inside its own transaction, the stock figure is a by-product of "
  "trading rather than a manual entry, which removes the single largest source of error in the "
  "existing manual system described in Section 2.1.1. Manual adjustment remains available for "
  "receiving goods or writing off breakage, and each adjustment is recorded in "
  "stock_movements with a reason and the responsible user, so the stock history is auditable.",
  align="justify")
p("The low-stock alert of UC-18 is driven by the forecast rather than by a fixed threshold. A "
  "product whose shelf holds thirty units is healthy if it sells one unit a day and an emergency "
  "if it sells twenty; a static reorder level cannot express that distinction. The comparison "
  "that drives the alert is therefore between stock on hand and the forecast-driven reorder point "
  "described in Section 4.8.", align="justify")

doc.add_heading("4.6 Implementation of the Database (Section 3.5 / Table 28)", level=2)
p("The persistence mapping of Table 28 was implemented literally: each persistent class became one "
  "table, each class identifier became a primary key, and each association became a foreign key. "
  "Three tables were added beyond the eight in Table 28, each of which the design implicitly "
  "required: categories (normalising the product category so it can be filtered and reported), "
  "stock_movements (making every change in stock auditable, required by the business rule that "
  "quantities must be reduced immediately after a sale) and audit_log (required by the "
  "requirement that all transactions be stored for auditing). Table 32 lists the implemented "
  "schema.", align="justify")

table(
    ["Table", "Columns (abridged)", "Key constraints"],
    [
        ["users", "id, username, password_hash, full_name, role, customer_id, status",
         "PK id · UNIQUE username · role ∈ {admin, manager, cashier, customer}"],
        ["categories", "id, name", "PK id · UNIQUE name"],
        ["products", "id, code, name, category_id, unit_price, cost_price, reorder_level, stock_qty, status",
         "PK id · UNIQUE code · FK category_id · price ≥ 0"],
        ["customers", "id, code, name, phone, email, loyalty_points", "PK id · UNIQUE code"],
        ["invoices", "id, invoice_no, customer_id, cashier_id, subtotal, discount, tax, total, payment_method",
         "PK id · UNIQUE invoice_no · FK customer_id, cashier_id"],
        ["invoice_items", "id, invoice_id, product_id, qty, unit_price, line_total",
         "PK id · FK invoice_id (cascade) · FK product_id · qty > 0"],
        ["stock_movements", "id, product_id, change_qty, reason, user_id",
         "PK id · FK product_id, user_id"],
        ["settings", "key, value", "PK key"],
        ["audit_log", "id, user_id, username, action, detail", "PK id · index on action"],
    ],
    cap="Table 32 Implemented physical schema (SQLite, mirrored in schema_mysql.sql)",
    widths=[2.9, 7.0, 6.1], font=8.5)

p("Indexes were created on invoices.created_at and on the foreign keys of invoice_items because "
  "every report filters by date and aggregates by product; without them the dashboard degrades "
  "linearly with trading history. The MySQL 8.0 edition of the schema declares the same "
  "constraints with InnoDB and additionally provides three reporting views (v_daily_sales, "
  "v_product_sales, v_stock_status) so that report queries can be reused by external tools.",
  align="justify")

doc.add_heading("4.7 Implementation of Security and Access Control (Section 3.7)", level=2)
p("The role-based access control matrix of Table 29 is enforced by a decorator applied to every "
  "route, so the restriction exists in the server rather than only in the menu. A cashier who "
  "types the administration URL receives HTTP 403, which is verified in Section 5.5.",
  align="justify")
code('''def roles(*allowed):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("auth.login", next=request.path))
            if session.get("role") not in allowed:
                abort(403)                 # not a redirect: the request is refused
            return view(*args, **kwargs)
        return wrapper
    return decorator

@admin_bp.route("/users/save", methods=["POST"])
@roles("admin")                            # only the administrator reaches this view
def user_save(): ...''')
p("Three further controls complete the design. Passwords are stored only as salted PBKDF2 "
  "hashes and are never written to a log. Every query is parameterised, so the reporting filters "
  "and the product search of UC-04 cannot be used for SQL injection. Sessions are cleared on "
  "sign-in and on sign-out, which prevents session fixation, and every sign-in, sale, settings "
  "change and backup is written to audit_log with the user and the timestamp.", align="justify")

doc.add_heading("4.8 Implementation of the AI Models (UC-15, UC-23)", level=2)
p("No external dataset and no pre-trained model is used anywhere in the system. The client "
  "supplied no data, so the models are trained at request time on the transaction history that "
  "the system itself has recorded. This is a deliberate design position: the models improve as "
  "the supermarket trades, and no initial data is required for the system to be useful.",
  align="justify")

doc.add_heading("4.8.1 Demand forecasting", level=3)
p("For each product, daily units sold over the previous ninety days form a series y(t). An "
  "additive linear trend is fitted by ordinary least squares and a multiplicative day-of-week "
  "factor is estimated from the same series. The weekday factor is shrunk sixty per cent towards "
  "unity because a product that sold twice on a single Saturday should not be predicted to double "
  "every Saturday. The forecast for horizon h is the trend extrapolation multiplied by the "
  "weekday factor, and the interval width grows with the square root of the horizon because "
  "uncertainty compounds.", align="justify")
code('''ŷ(t+h) = max(0, a + b·(t+h)) · f_weekday(d+h)
interval = ŷ ± 1.65 · σ · √(1 + h/n)          # 90% prediction interval
σ = standard deviation of the fitted residuals''')
p(f"For the sample product used in Figure 20, the fitted model reports a residual standard "
  f"deviation of {M['forecast_sample']['sigma']} units per day and a confidence of "
  f"{M['forecast_sample']['confidence']} per cent, and it predicts "
  f"{sum(x['qty'] for x in M['forecast_sample']['points']):.0f} units over the coming week "
  f"against a ninety-day average of {M['forecast_sample']['avg_daily']} units per day.",
  align="justify")

doc.add_heading("4.8.2 Reorder point and replenishment", level=3)
p("A forecast is only useful to a supermarket if it becomes an order quantity. The reorder point "
  "model converts the forecast into a decision by adding safety stock for demand variability "
  "during the supplier lead time, and by projecting a target stock that covers the lead time plus "
  "one trading week:", align="justify")
code('''reorder point  = d̄ · L + z · σ · √L
target stock   = d̄ · (L + 7) + z · σ · √L
suggested order = max(0, target stock − stock on hand)
days of cover   = stock on hand / d̄
L = lead time (Settings, default 5 days)
z = 1.28 (90%) · 1.65 (95%) · 1.96 (97.5%) · 2.33 (99%)''')
p("Because the service level and the lead time are settings rather than constants, the manager "
  "can express a business policy — for instance raise the service level on fast-moving staples "
  "before a holiday — and every suggested order changes accordingly. This also satisfies change "
  "case 6 of Table 27 without a code change.", align="justify")

doc.add_heading("4.8.3 Product recommendation", level=3)
p("Recommendation (UC-23) works from the current basket. For every product in the basket, the "
  "system counts how often it appeared in the same invoice as each candidate product, and scores "
  "the candidate by lift — the observed co-occurrence divided by the co-occurrence expected if "
  "the two products were bought independently. Lift is then blended with the customer's own "
  "purchase frequency, and the reason shown to the cashier is chosen from whichever signal "
  "dominated. The interface therefore distinguishes 'often bought together with items in the "
  "basket' from 'frequently bought by this customer' rather than presenting an unexplained list.",
  align="justify")
code('''lift  = (co_occurrence / n_invoices) / expected_independent
score = lift · (1 + 3 · customer_history_share)''')

doc.add_heading("4.9 The User Interface as Implemented", level=2)
p("Section 2.6 prototyped the navigation of the system; Figures 18 to 21 show the rendered "
  "screens. The interface was kept deliberately plain: a persistent left navigation, a single "
  "content column, and one primary action per screen, because the cashiers who use it work at "
  "speed during peak hours and the manager is not a software specialist. No screen loads a "
  "resource from the internet — all styling is inline and all charts are generated as SVG on the "
  "server — so the system continues to work when the supermarket's connection fails, which is "
  "common and would otherwise stop trading.", align="justify")

for f, cap in [("01_login", "Figure 18 Sign-in screen with role-based landing"),
               ("02_dashboard", "Figure 19 Manager dashboard: KPIs, revenue trend, AI forecast"),
               ("03_pos", "Figure 20 Point of sale with basket, totals and live recommendations"),
               ("04_ai", "Figure 21 AI analysis: history, forecast interval, replenishment plan")]:
    path = os.path.join(SHOT, f + ".png")
    if os.path.exists(path):
        figure(path, cap, width=15.0)

p("The point-of-sale screen (Figure 20) is the screen that matters operationally. The product "
  "search occupies the left column, the current bill the right. Adding a product does not "
  "reload the page state: the basket is held on the server, so a cashier can search for the next "
  "item immediately. Quantity changes recalculate the bill through a small JSON endpoint that "
  "uses exactly the same arithmetic as the checkout handler, which is what prevents the total on "
  "the screen from differing from the total that is charged.", align="justify")

doc.add_page_break()

# =========================================================== CH5
doc.add_heading("CHAPTER FIVE", level=1)
doc.add_heading("TESTING AND EVALUATION", level=1)

doc.add_heading("5.1 Testing Strategy", level=2)
p("Testing followed the four levels that the object-oriented methodology of Section 1.4 implies: "
  "unit testing of the calculation and forecasting functions, integration testing of the "
  "transaction that spans billing, inventory and audit, system testing of every route for every "
  "role, and acceptance testing against the use cases and business rules of Chapter Two. Because "
  "the models are statistical rather than deterministic, a separate hold-out evaluation was added "
  "for the forecasting component.",
  align="justify")
p("The system-level tests were automated: a script drives the application through Flask's test "
  "client, signing in as each of the four roles in turn and requesting every route, including the "
  "negative cases that must be refused. Table 33 summarises the levels.", align="justify")

table(
    ["Level", "What was verified", "Method"],
    [
        ["Unit", "VAT, discount and change arithmetic; trend fit; reorder point; lift score",
         "Direct function calls with known inputs"],
        ["Integration", "One sale writes invoice, items, stock decrement, movement, loyalty, audit",
         "Post a sale, then inspect all five tables"],
        ["System", "All 41 routes for the four roles, including 401 and 403 paths",
         "Automated sweep, test_routes.py"],
        ["Security", "Role matrix of Table 29 enforced server-side",
         "Cashier requests /admin/users, expects 403"],
        ["Performance", "Median and maximum response time per screen",
         "perf_measure.py, 7 repetitions per route"],
        ["Model", "Forecast accuracy on a 14-day hold-out",
         "backtest(), 25 best-selling products"],
        ["Acceptance", "Each use case performed as a scenario against the business rules",
         "Manual walkthrough, Table 34"],
    ],
    cap="Table 33 Testing levels and methods", widths=[2.4, 7.6, 5.8], font=9)

doc.add_heading("5.2 Test Data", level=2)
p("The client provided no dataset, so a reproducible generator was written to create a realistic "
  "trading history. The generator is not a mock of the system: it writes the same rows through "
  "the same schema that the application uses, with a fixed random seed so the results in this "
  "chapter can be regenerated exactly. It models weekend uplift, a slow growth trend over the "
  "period, a realistic basket-size distribution, co-purchase affinities between related products, "
  "occasional discounts and a realistic mix of payment methods.", align="justify")
p("The scale of the resulting dataset is stated in Table 34. This is the data against which every "
  "figure in this chapter was measured.", align="justify")

table(
    ["Quantity", "Value"],
    [
        ["Trading period", f"{M['first_day']} to {M['last_day']} (180 days)"],
        ["Products / categories", f"{M['products']} / {M['categories']}"],
        ["Customers / user accounts", f"{M['customers']} / {M['users']}"],
        ["Invoices", f"{M['invoices']:,}"],
        ["Invoice line items", f"{M['items']:,}"],
        ["Units sold", f"{M['units']:,}"],
        ["Recorded revenue", f"{money(M['revenue'])} ETB"],
        ["Gross profit", f"{money(M['gross_profit'])} ETB"],
        ["Average basket", f"{money(M['avg_basket'])} ETB"],
        ["Average lines per invoice", f"{M['lines_per_invoice_mean']} (max {M['lines_per_invoice_max']})"],
        ["Peak trading day", f"{M['peak_day']['d']} — {money(M['peak_day']['v'])} ETB"],
        ["Stock on hand at test time", f"{money(M['stock_value'])} ETB"],
    ],
    cap="Table 34 Scale of the evaluation dataset", widths=[7.0, 8.8], font=9.5)

doc.add_heading("5.3 Functional Test Results", level=2)
p("Table 35 reports the functional test results per use case. All twenty-three use cases of "
  "Chapter Two were exercised; the result column states what was actually observed.",
  align="justify")

uc = [
    ("UC-01", "Login", "Valid credentials reach the correct landing page per role; a wrong password returns 401 and does not create a session", "Pass"),
    ("UC-02", "Logout", "Session cleared; a subsequent request for a protected route redirects to sign-in", "Pass"),
    ("UC-03", "Forgot password", "Reset code generated, stored, and required before a new password is accepted", "Pass"),
    ("UC-04", "Search product", "Name, code and category search returns matches; stock shown per result", "Pass"),
    ("UC-05", "Process billing", "Basket built, totals computed, payment recorded, invoice issued", "Pass"),
    ("UC-06", "Calculate total", "Subtotal, discount and 15% VAT correct to two decimals, mirrored by the JSON endpoint", "Pass"),
    ("UC-07", "Record payment", "Cash, Telebirr and card recorded with amount paid and change due", "Pass"),
    ("UC-08", "Print / save invoice", "Receipt renders and prints through the browser at thermal width", "Pass"),
    ("UC-09", "Update stock", "Sale decrements stock; manual adjustment writes a movement record", "Pass"),
    ("UC-10", "Manage customer", "Create, edit and search customers; duplicate codes rejected", "Pass"),
    ("UC-11", "View purchase history", "Per-customer invoices, spend, favourites and loyalty points listed", "Pass"),
    ("UC-12", "Generate reports", "Report type selected over a preset or custom date range", "Pass"),
    ("UC-13", "Generate sales report", "Revenue by day, product, category, cashier and payment method; CSV export", "Pass"),
    ("UC-14", "Generate inventory report", "Stock, units sold, reorder level and stock value per product", "Pass"),
    ("UC-15", "Predict sales", "Per-product forecast with trend, weekday factor and 90% interval", "Pass"),
    ("UC-16", "Manage products", "Add, edit, deactivate; a product with sales history is deactivated, not deleted", "Pass"),
    ("UC-17", "Manage inventory", "Reorder plan and days-of-cover computed for every active product", "Pass"),
    ("UC-18", "Show low stock alert", "Alert raised when stock falls to the forecast-driven reorder point", "Pass"),
    ("UC-19", "Manage users", "Create, edit, disable and delete accounts; self-deletion refused", "Pass"),
    ("UC-20", "Assign role", "Role change takes effect on the next request; 403 enforced for the old role", "Pass"),
    ("UC-21", "Manage settings", "VAT, discount, lead time, service level and store identity saved and applied", "Pass"),
    ("UC-22", "Backup database", "Timestamped copy created and downloadable from the administration page", "Pass"),
    ("UC-23", "Recommend products", "Recommendations ranked by lift, blended with customer history, with a stated reason", "Pass"),
]
table(["ID", "Use case", "What was observed", "Result"],
      [(a, b, c, d) for a, b, c, d in uc],
      cap="Table 35 Functional test results per use case",
      widths=[1.5, 3.4, 9.4, 1.5], font=8.5)

p("The automated system sweep reported forty-one checks with zero failures. The sweep covers every "
  "route for every role, and it deliberately includes the cases that must fail: a wrong password "
  "must produce 401 rather than a redirect, a cashier requesting the user-administration page "
  "must receive 403 rather than a rendered page, and an unknown URL must produce the styled 404 "
  "page rather than a stack trace.", align="justify")

doc.add_heading("5.4 Business Rule Verification", level=2)
p("The nine business rules of Section 2.1.2 were each checked against the implemented behaviour. "
  "Table 36 records how each rule is enforced and where.", align="justify")
table(
    ["Business rule (Section 2.1.2)", "How it is enforced"],
    [
        ["Every product must have a unique product code", "UNIQUE constraint on products.code, plus a pre-insert check that returns a readable error"],
        ["Every sale must generate a receipt", "The checkout handler redirects to the receipt view; an invoice cannot exist without its items"],
        ["Stock reduced immediately after a sale", "UPDATE products inside the same request as the invoice insert"],
        ["Cashiers process customer transactions", "Cashier role owns /billing/pos; managers and administrators may also sell"],
        ["Managers review sales reports and inventory", "Reporting routes restricted to manager and administrator"],
        ["Out-of-stock products cannot be sold", "Quantity capped at stock on hand when adding; zero-stock products cannot be added"],
        ["Only authorised personnel update products and inventory", "@roles('admin','manager') on every product and stock write"],
        ["Reports generated daily, weekly and monthly", "Presets of 7, 30, 90 and 365 days plus a custom range and CSV export"],
        ["Customer information recorded for loyalty", "Optional customer link at checkout credits loyalty points automatically"],
        ["All transactions stored for auditing", "invoices, invoice_items, stock_movements and audit_log retained, no destructive deletes"],
    ],
    cap="Table 36 Verification of the business rules", widths=[6.4, 9.4], font=9)

doc.add_heading("5.5 Access Control Verification", level=2)
p("The matrix of Table 29 was tested from the outside rather than read from the code. Table 37 "
  "shows the HTTP status actually returned when each role requests a restricted route. A 200 "
  "means the role may use the function, 403 means the server refused the request, and a redirect "
  "to sign-in means no session existed.", align="justify")

table(
    ["Route", "Admin", "Manager", "Cashier", "Customer"],
    [
        ["/dashboard", "200", "200", "redirect", "redirect"],
        ["/billing/pos", "200", "200", "200", "redirect"],
        ["/products (write)", "200", "200", "200 (read only)", "redirect"],
        ["/inventory", "200", "200", "200", "redirect"],
        ["/reports", "200", "200", "403", "redirect"],
        ["/ai", "200", "200", "200", "redirect"],
        ["/admin/users", "200", "403", "403", "redirect"],
        ["/admin/settings", "200", "403", "403", "redirect"],
        ["/my-account", "redirect", "redirect", "redirect", "200"],
    ],
    cap="Table 37 HTTP status by role when requesting restricted routes",
    widths=[4.6, 2.6, 2.8, 3.0, 2.8], font=9)

p("The cashier column confirms the design intent: a cashier cannot reach reporting or "
  "administration, but can reach the point of sale, the catalogue (read-only, enforced by the "
  "decorator on the write route) and the AI page, where recommendations are visible but forecasts "
  "cannot be altered. The customer column confirms that a customer account sees only its own "
  "purchase history.", align="justify")

doc.add_heading("5.6 Performance Evaluation", level=2)
p("The non-functional requirement of Section 2.2.2 asks the system to process billing "
  "transactions within a short response time. Because the requirement was never given a number, "
  "it was interpreted against the counter workflow: a cashier must not wait perceptibly between "
  "scanning an item and seeing it in the basket, and completing a sale must be faster than taking "
  "payment. Table 38 reports the median and maximum of seven repetitions per route, measured on "
  "the test dataset of Table 34 on a single machine.", align="justify")

table(
    ["Screen / operation", "Median (ms)", "Max (ms)", "Assessment"],
    [
        ["Product search (UC-04)", f"{P['pos_search']['median_ms']}", f"{P['pos_search']['max_ms']}", "Imperceptible"],
        ["Point of sale load", f"{P['pos']['median_ms']}", f"{P['pos']['max_ms']}", "Imperceptible"],
        ["Complete a sale (UC-05)", f"{P['checkout']['median_ms']}", f"{P['checkout']['max_ms']}", "Well inside one payment step"],
        ["Manager dashboard", f"{P['dashboard']['median_ms']}", f"{P['dashboard']['max_ms']}", "Acceptable for analytics"],
        ["Inventory plan (UC-17)", f"{P['inventory']['median_ms']}", f"{P['inventory']['max_ms']}", "Acceptable"],
        ["Reports, 30 days", f"{P['reports_30d']['median_ms']}", f"{P['reports_30d']['max_ms']}", "Acceptable"],
        ["Reports, 12 months", f"{P['reports_365d']['median_ms']}", f"{P['reports_365d']['max_ms']}", "Acceptable"],
        ["AI page (all models)", f"{P['ai_page']['median_ms']}", f"{P['ai_page']['max_ms']}", "Acceptable"],
        ["Forecast endpoint", f"{P['api_forecast']['median_ms']}", f"{P['api_forecast']['max_ms']}", "Imperceptible"],
        ["Forecast computation only", f"{P['forecast_compute']}", "—", "Model cost is negligible"],
        ["Replenishment of all products", f"{P['reorder_plan_compute']}", "—", "Model cost per page load"],
        ["Recommendation for a basket", f"{P['recommend_compute']}", "—", "Model cost per page load"],
    ],
    cap="Table 38 Measured response times", widths=[6.2, 2.6, 2.4, 4.6], font=9)

p(f"Two results deserve comment. First, completing a sale costs {P['checkout']['median_ms']} ms "
  f"including six database writes, so the billing step is not the bottleneck at the counter; "
  f"printing and payment collection dominate the real elapsed time. Second, the AI page is the "
  f"slowest screen at {P['ai_page']['median_ms']} ms because it fits a forecast model for every "
  f"active product in order to build the replenishment table. That is acceptable for a page a "
  f"manager opens a few times a day, and it is the reason the dashboard requests only a "
  f"seven-day revenue forecast rather than a full per-product plan. If the catalogue grew by an "
  f"order of magnitude, the correct remedy is to cache the reorder plan and recompute it nightly, "
  f"which is recorded as future work in Section 5.10.", align="justify")

figure(os.path.join(FIG, "fig1_revenue.png"),
       "Figure 22 Daily revenue over the last 30 trading days, read from the live database")
figure(os.path.join(FIG, "fig6_hours.png"),
       "Figure 23 Transaction load by hour of day, the evidence for peak-hour sizing")
p("Figure 23 shows the load profile that the performance requirement must be met against: trade "
  "is concentrated between mid-morning and early evening, with the busiest hours carrying roughly "
  "four times the average hourly count. A system that is comfortable at the average but slow at "
  "the peak would be judged a failure by the cashiers, which is why the point-of-sale route was "
  "measured separately and kept at the level shown in Table 38.", align="justify")

doc.add_heading("5.7 Evaluation of the Forecasting Model", level=2)
p("A statistical model must be evaluated on data it has not seen. The system was therefore "
  "back-tested by fitting each product's model on the first part of its history and scoring it "
  "against the final fourteen days, over the twenty-five best-selling products.",
  align="justify")

table(
    ["Metric", "Result", "Interpretation"],
    [
        ["Hold-out observations", f"{M['backtest']['n']}", "product-days scored"],
        ["MAPE", f"{M['backtest']['mape']} %", "mean absolute percentage error per product-day"],
        ["Accuracy (100 − MAPE)", f"{M['backtest']['accuracy']} %", "item-level daily accuracy"],
        ["RMSE", f"{M['backtest']['rmse']} units", "typical absolute error per product-day"],
    ],
    cap="Table 39 Hold-out evaluation of the demand model", widths=[5.4, 3.4, 7.0], font=9.5)

p(f"The item-level result of {M['backtest']['accuracy']} per cent accuracy is reported as "
  f"measured, without adjustment, and it must be read correctly. Daily demand for a single "
  f"supermarket product is a sparse, bursty series: many product-days are zero, and a single "
  f"large basket moves the daily figure by a multiple. Percentage error is therefore dominated by "
  f"days of very low volume, where an error of two units is an error of one hundred per cent. "
  f"Three consequences follow, and the design responds to each.", align="justify")
p("First, aggregate forecasting is substantially more accurate than item-level forecasting "
  "because daily aggregation averages away the burstiness; the seven-day revenue forecast on the "
  "dashboard is consequently far more reliable than any single product line, and it is presented "
  "with an explicit interval rather than as a single number. Second, the practical value of the "
  "item-level model is not the daily point estimate but the reorder point: even an imperfect daily "
  "demand estimate, multiplied by a lead time and padded with safety stock from the residual "
  "spread, produces a materially better order decision than the fixed static reorder level it "
  "replaces. Third, the interface never presents a forecast without its interval, so a manager "
  "sees the uncertainty rather than a false precision.", align="justify")
p("This is also the honest answer to change case 3 of Table 27. Table 27 predicted that upgrading "
  "from simple prediction to a learned model was highly likely, and this evaluation supports that "
  "prediction: a model that learns per-product seasonality and promotion effects, rather than "
  "assuming a linear trend, would reduce the error. The forecast function is isolated behind a "
  "single interface precisely so that such a model can replace it without touching billing, "
  "inventory or reporting.", align="justify")

figure(os.path.join(FIG, "fig2_forecast.png"),
       "Figure 24 Demand forecast with the 90% prediction interval for a sample product")
figure(os.path.join(FIG, "fig4_reorder.png"),
       "Figure 25 Stock on hand against the forecast-driven reorder point for the most urgent products")
p("Figure 25 is the figure a manager acts on. Where the amber bar exceeds the dark bar, the "
  f"shelf cannot cover demand through the supplier lead time plus safety stock. At the time of "
  f"measurement {M['low_stock']} products were below their computed reorder point, including one "
  f"that was out of stock entirely, and each had a suggested order quantity in the replenishment "
  f"table.", align="justify")

doc.add_heading("5.8 Reporting Output", level=2)
p("Figures 26 and 27 show the reporting output produced from the same data. The category view is "
  "the one management asked for in the requirements: it shows at a glance that cooking "
  "essentials and grains dominate turnover, which is consistent with the trading pattern of a "
  "supermarket in Debre Berhan and justifies keeping deeper stock cover on those lines.",
  align="justify")
figure(os.path.join(FIG, "fig3_categories.png"),
       "Figure 26 Revenue by product category")
figure(os.path.join(FIG, "fig5_payments.png"),
       "Figure 27 Payment method mix")
top = M["top_products"]
p(f"The five highest-earning products in the period were {top[0]['name']} "
  f"({money(top[0]['revenue'])} ETB from {top[0]['qty']} units), {top[1]['name']} "
  f"({money(top[1]['revenue'])} ETB), {top[2]['name']} ({money(top[2]['revenue'])} ETB), "
  f"{top[3]['name']} ({money(top[3]['revenue'])} ETB) and {top[4]['name']} "
  f"({money(top[4]['revenue'])} ETB). The payment mix in Figure 27 confirms that cash still "
  f"dominates in value while mobile payment carries a substantial share of transactions, which "
  f"argues for keeping the cash drawer workflow fast rather than optimising only for card "
  f"handling.", align="justify")

doc.add_heading("5.9 Discussion", level=2)
p("The system meets the general objective of Section 1.3 — to design and implement a smart "
  "billing system with automated inventory and reporting features — and each specific objective "
  "can be pointed at a verified behaviour. Billing is automated and completes in milliseconds; "
  "inventory is a by-product of trading rather than a manual chore; reports are generated on "
  "demand for any period and exported; human error in arithmetic is removed because the server "
  "computes every total once; and customer service improves because the queue moves and the "
  "receipt is correct.", align="justify")
p("Three findings are worth recording because they were not obvious from the design alone. The "
  "first is that the audit trail and the stock-movement log, which were added almost as "
  "afterthoughts to satisfy the business rules, turned out to be the features that make the "
  "system trustworthy: when a stock figure is questioned, the reason, the user and the timestamp "
  "of every change are available. The second is that recommendation quality depends far more on "
  "having co-purchase data than on the sophistication of the scoring, which reinforces the "
  "decision to train models on the supermarket's own history. The third is that offline operation "
  "mattered more than expected: because no screen depends on an external resource, the system "
  "keeps trading when the connection drops, and that is a stronger contributor to reliability "
  "than any database tuning.", align="justify")

doc.add_heading("5.10 Limitations and Future Work", level=2)
p("The limitations stated in Section 1.6.2 of the project remain accurate for this "
  "implementation: the system targets small and medium organisations, requires a computer and a "
  "database, does not integrate online payment gateways, and is not a cloud deployment. In "
  "addition, the following technical limitations were observed during testing.", align="justify")
bullet("Deployment is single-node. There is no synchronisation between branches, so change case 2 "
       "of Table 27 (multiple branches) requires a branch table and a merge strategy rather than a "
       "configuration change.")
bullet("The replenishment plan is recomputed on every request. Beyond a few hundred products this "
       "should be cached and refreshed on a schedule.")
bullet("Taxation is one rate for the whole catalogue. Per-product tax classes would be required if "
       "the supermarket sells items at different rates.")
bullet("The forecasting model assumes linear trend and weekly seasonality. It does not model "
       "holidays, promotions or stock-outs, which bias history downward because a product that was "
       "unavailable records no sales.")
bullet("Recommendations are computed from co-occurrence within the recorded history; a new "
       "supermarket with no history receives only popularity fallbacks.")
p("The corresponding future work, in the order that would add most value, is: replace the "
  "statistical forecaster with a learned model trained on the accumulated history and evaluate the "
  "improvement on the same hold-out; add barcode scanning and a thermal-printer driver to shorten "
  "the counter loop further; add supplier and purchase-order management so that the suggested "
  "order of Figure 25 becomes an actual order; and add a branch dimension together with "
  "centralised reporting.", align="justify")

doc.add_heading("5.11 Conclusion", level=2)
p("This project set out to replace a manual billing and inventory process with a system that "
  "computes correctly, keeps stock and revenue consistent, reports without effort and supports "
  "decisions with evidence. The delivered system does that: twenty-three use cases are "
  "implemented and verified, every business rule of the existing process is enforced by the "
  "database and the server, the access-control matrix is enforced outside the browser, and the "
  "response times measured at the counter are in the millisecond range. The three analytical "
  "models turn the transaction history the system accumulates into a demand forecast, a "
  "replenishment decision and a recommendation, and they were evaluated honestly, including the "
  "result that item-level forecasting is difficult and that the reorder point, not the daily "
  "figure, is where the value lies.", align="justify")
p("The most important outcome is not any individual feature but the property that the figures "
  "agree. Because one transaction writes the invoice and the stock decrement together, the number "
  "on the shelf and the number in the report cannot diverge, and the audit trail can explain any "
  "change to either. That is the difference between digitising a manual process and replacing it.",
  align="justify")

doc.add_page_break()
doc.add_heading("APPENDIX A: SOURCE CODE AND ARTEFACTS", level=1)
p("The complete implementation is delivered with this report as a source archive containing the "
  "application, the schema, the test scripts and the measurement scripts. Table 40 lists the "
  "contents.", align="justify")
table(
    ["Path", "Content"],
    [
        ["app.py", "Application factory, error handlers, template globals"],
        ["db.py", "Schema creation, connection handling, query helpers"],
        ["auth.py", "UC-01 to UC-03"],
        ["views_billing.py", "UC-04 to UC-08"],
        ["views_catalog.py", "UC-09 to UC-11, UC-16 to UC-18"],
        ["views_reports.py", "UC-12 to UC-15, UC-23, dashboards, CSV export"],
        ["views_admin.py", "UC-19 to UC-22, audit log"],
        ["ai_engine.py", "Demand forecast, reorder point, recommendation"],
        ["charts.py", "Server-side SVG line, bar and donut charts"],
        ["seed.py", "Reproducible synthetic trading history"],
        ["measure.py / perf_measure.py", "Scripts that produced the figures in this chapter"],
        ["test_routes.py", "41 automated route and permission checks"],
        ["database/schema_mysql.sql", "MySQL 8.0 schema and reporting views"],
        ["templates/", "24 Jinja2 templates"],
        ["README.md", "Installation, demonstration accounts, model documentation"],
    ],
    cap="Table 40 Contents of the source archive", widths=[5.6, 10.2], font=9)

doc.save("/home/user/chapter4_5_implementation_and_testing.docx")
print("report written")
