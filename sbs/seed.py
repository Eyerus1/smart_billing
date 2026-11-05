"""Synthetic data generator.

The client (Mesob Supermarket) provided no dataset for the project, so the
system ships with a generator that creates a realistic, reproducible trading
history. This is what the AI models train on and what makes the dashboard,
reports and forecasts demonstrable. Nothing here is real customer data.

    python seed.py            # build data/smart_billing.db from scratch
    python seed.py --days 240 # longer history
"""
import argparse
import os
import random
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from db import connect, init_db, DB_PATH

random.seed(20260601)

CATEGORIES = [
    "Grains & Cereals", "Spices & Sauces", "Cooking Essentials", "Beverages",
    "Dairy & Eggs", "Bakery", "Household", "Personal Care", "Snacks",
]

# (code, name, category, unit, price, cost, reorder level, popularity weight)
PRODUCTS = [
    ("GR-001", "Teff Flour 5kg", "Grains & Cereals", "pack", 480, 410, 25, 9),
    ("GR-002", "White Rice 5kg", "Grains & Cereals", "pack", 320, 265, 20, 7),
    ("GR-003", "Wheat Flour 5kg", "Grains & Cereals", "pack", 290, 245, 20, 8),
    ("GR-004", "Maize Flour 5kg", "Grains & Cereals", "pack", 210, 175, 18, 6),
    ("GR-005", "Pasta Spaghetti 500g", "Grains & Cereals", "pack", 45, 34, 40, 10),
    ("GR-006", "Macaroni 500g", "Grains & Cereals", "pack", 42, 32, 40, 8),
    ("GR-007", "Oats 500g", "Grains & Cereals", "pack", 120, 95, 15, 3),
    ("SP-001", "Berbere 250g", "Spices & Sauces", "pack", 65, 48, 45, 11),
    ("SP-002", "Shiro Powder 500g", "Spices & Sauces", "pack", 55, 40, 45, 12),
    ("SP-003", "Turmeric 100g", "Spices & Sauces", "pack", 35, 24, 30, 5),
    ("SP-004", "Black Pepper 100g", "Spices & Sauces", "pack", 48, 35, 30, 5),
    ("SP-005", "Tomato Paste 400g", "Spices & Sauces", "can", 78, 60, 35, 7),
    ("SP-006", "Cooking Salt 1kg", "Spices & Sauces", "pack", 22, 15, 50, 9),
    ("CE-001", "Sunflower Oil 3L", "Cooking Essentials", "bottle", 620, 545, 20, 10),
    ("CE-002", "Sunflower Oil 1L", "Cooking Essentials", "bottle", 235, 200, 25, 8),
    ("CE-003", "Sugar 2kg", "Cooking Essentials", "pack", 145, 120, 30, 10),
    ("CE-004", "Honey 500g", "Cooking Essentials", "jar", 380, 320, 10, 3),
    ("BE-001", "Bottled Water 1.5L", "Beverages", "bottle", 18, 12, 60, 12),
    ("BE-002", "Soft Drink 1L", "Beverages", "bottle", 45, 33, 40, 9),
    ("BE-003", "Mango Juice 1L", "Beverages", "carton", 95, 75, 25, 5),
    ("BE-004", "Coffee Beans 500g", "Beverages", "pack", 340, 280, 15, 6),
    ("BE-005", "Black Tea 25 bags", "Beverages", "pack", 85, 65, 25, 7),
    ("DY-001", "Fresh Milk 1L", "Dairy & Eggs", "carton", 65, 52, 30, 9),
    ("DY-002", "Yogurt 500ml", "Dairy & Eggs", "tub", 55, 42, 25, 6),
    ("DY-003", "Eggs (30 pcs)", "Dairy & Eggs", "tray", 260, 220, 15, 8),
    ("DY-004", "Butter 250g", "Dairy & Eggs", "pack", 190, 155, 15, 4),
    ("DY-005", "Cheese 250g", "Dairy & Eggs", "pack", 220, 180, 12, 3),
    ("BK-001", "White Bread 600g", "Bakery", "loaf", 28, 20, 40, 13),
    ("BK-002", "Brown Bread 600g", "Bakery", "loaf", 32, 24, 30, 7),
    ("BK-003", "Sweet Biscuits 200g", "Bakery", "pack", 40, 29, 35, 6),
    ("HH-001", "Laundry Soap Bar", "Household", "bar", 35, 25, 50, 9),
    ("HH-002", "Dishwashing Liquid 500ml", "Household", "bottle", 75, 58, 30, 5),
    ("HH-003", "Toilet Paper 4 rolls", "Household", "pack", 90, 70, 30, 7),
    ("HH-004", "Matches (10 boxes)", "Household", "pack", 25, 16, 40, 5),
    ("HH-005", "Candles (6 pcs)", "Household", "pack", 60, 45, 25, 4),
    ("PC-001", "Bath Soap 100g", "Personal Care", "bar", 45, 32, 40, 7),
    ("PC-002", "Toothpaste 100ml", "Personal Care", "tube", 85, 65, 30, 6),
    ("PC-003", "Shampoo 400ml", "Personal Care", "bottle", 210, 170, 18, 4),
    ("PC-004", "Sanitary Pads 10 pcs", "Personal Care", "pack", 70, 52, 25, 5),
    ("SN-001", "Potato Chips 100g", "Snacks", "pack", 30, 21, 40, 8),
    ("SN-002", "Roasted Peanuts 200g", "Snacks", "pack", 55, 40, 25, 5),
    ("SN-003", "Chocolate Bar 80g", "Snacks", "bar", 65, 48, 25, 6),
]

CUSTOMERS = [
    "Abebe Kebede", "Tigist Alemu", "Hanna Girma", "Solomon Tesfaye", "Marta Bekele",
    "Yohannes Desta", "Selam Tadesse", "Dawit Mulugeta", "Rahel Assefa", "Kalkidan Wondimu",
    "Getachew Hailu", "Meseret Abate", "Biruk Negash", "Eden Fikru", "Samuel Mengistu",
    "Aster Gidey", "Fikerte Lemma", "Nahom Ayalew", "Sara Teshome", "Yared Berhanu",
    "Zewditu Mekonnen", "Endale Shimelis", "Bethel Demissie", "Kidus Gebre", "Liya Haile",
    "Mulugeta Sisay", "Nardos Tekle", "Omer Yusuf", "Saba Girmay", "Tekle Wolde",
    "Wubet Ayele", "Yeshiwork Tsegaye", "Zelalem Kassa", "Almaz Dinku", "Binyam Cheru",
    "Chaltu Bulti", "Dagmawi Zewdu", "Elshaday Mamo", "Fasil Anteneh", "Genet Shiferaw",
]

# Co-purchase affinities used to give the recommender real signal.
BUNDLES = [
    ("GR-001", "SP-001"), ("GR-001", "SP-002"), ("GR-003", "CE-001"),
    ("GR-002", "SP-005"), ("GR-005", "SP-005"), ("BK-001", "DY-001"),
    ("BK-001", "DY-004"), ("BE-005", "CE-003"), ("CE-001", "CE-003"),
    ("DY-003", "BK-001"), ("HH-001", "HH-003"), ("PC-001", "PC-002"),
    ("BE-001", "SN-001"), ("BE-002", "SN-001"), ("GR-002", "CE-002"),
    ("SP-002", "CE-002"), ("GR-005", "GR-006"), ("DY-001", "BK-003"),
]


def build(days=180, seed_customers=False):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()

    conn = connect()
    cur = conn.cursor()
    ts = datetime.now()
    created = ts.strftime("%Y-%m-%d %H:%M:%S")

    # --- categories -------------------------------------------------------
    cat_id = {}
    for name in CATEGORIES:
        cur.execute("INSERT INTO categories(name) VALUES(?)", (name,))
        cat_id[name] = cur.lastrowid

    # --- products ---------------------------------------------------------
    prod_id, weights = {}, []
    for code, name, cat, unit, price, cost, reorder, weight in PRODUCTS:
        stock = random.randint(15, 220)
        cur.execute(
            """INSERT INTO products(code,name,category_id,unit,unit_price,cost_price,
                                    reorder_level,stock_qty,status,created_at)
               VALUES(?,?,?,?,?,?,?,?, 'active', ?)""",
            (code, name, cat_id[cat], unit, price, cost, reorder, stock, created),
        )
        prod_id[code] = cur.lastrowid
        weights.append(weight)

    # --- customers --------------------------------------------------------
    cust_ids = []
    if seed_customers:
        for i, name in enumerate(CUSTOMERS, start=1):
            cur.execute(
                """INSERT INTO customers(code,name,phone,email,address,loyalty_points,created_at)
                   VALUES(?,?,?,?,?,0,?)""",
                (
                    f"CUS-{i:04d}",
                    name,
                    f"09{random.randint(10000000, 99999999)}",
                    f"{name.split()[0].lower()}{i}@example.com",
                    f"Kebele {random.randint(1, 14)}, Debre Berhan",
                    created,
                ),
            )
            cust_ids.append(cur.lastrowid)

    # --- users ------------------------------------------------------------
    users = [
        ("admin", "Smart@123", "System Administrator", "admin", "admin@mesob.example", None),
        ("manager", "Smart@123", "Selamawit Bekele", "manager", "manager@mesob.example", None),
        ("cashier", "Smart@123", "Bereket Assefa", "cashier", "cashier1@mesob.example", None),
        ("cashier2", "Smart@123", "Meron Tadesse", "cashier", "cashier2@mesob.example", None),
    ]
    if seed_customers and cust_ids:
        users.append(("customer", "Smart@123", "Abebe Kebede", "customer", "customer@mesob.example", cust_ids[0]))

    for username, pwd, full, role, email, cid in users:
        cur.execute(
            """INSERT INTO users(username,password_hash,full_name,role,email,customer_id,status,created_at)
               VALUES(?,?,?,?,?,?, 'active', ?)""",
            (username, generate_password_hash(pwd), full, role, email, cid, created),
        )
    cashier_ids = [r[0] for r in cur.execute("SELECT id FROM users WHERE role='cashier'").fetchall()]

    # --- trading history ---------------------------------------------------
    tax_rate = 0.15
    codes = [p[0] for p in PRODUCTS]
    invoice_seq = 0
    start_day = (ts - timedelta(days=days)).replace(hour=8, minute=0, second=0, microsecond=0)

    for d in range(days):
        day = start_day + timedelta(days=d)
        weekday = day.weekday()
        # weekend uplift + gentle growth trend over the period
        base = 16 + 8 * (weekday >= 4) + 5 * (weekday == 6)
        growth = 1.0 + 0.35 * (d / max(days, 1))
        transactions = max(6, int(random.gauss(base * growth, 3)))

        for _ in range(transactions):
            hour = random.choice([9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19])
            minute = random.randint(0, 59)
            when = day.replace(hour=hour, minute=minute)
            if when > ts:
                continue

            basket_size = random.choices([1, 2, 3, 4, 5, 6], weights=[18, 26, 24, 16, 10, 6])[0]
            picked = random.choices(codes, weights=weights, k=basket_size)
            picked = list(dict.fromkeys(picked))
            for a, b in BUNDLES:
                if a in picked and b not in picked and random.random() < 0.72:
                    picked.append(b)
                elif b in picked and a not in picked and random.random() < 0.72:
                    picked.append(a)

            items, subtotal = [], 0.0
            for code in picked:
                qty = random.choices([1, 2, 3, 4], weights=[62, 24, 10, 4])[0]
                price = dict((p[0], p[4]) for p in PRODUCTS)[code]
                line = round(price * qty, 2)
                subtotal += line
                items.append((prod_id[code], code, qty, price, line))

            if not items:
                continue
            subtotal = round(subtotal, 2)
            discount = round(subtotal * 0.05, 2) if random.random() < 0.12 else 0.0
            tax = round((subtotal - discount) * tax_rate, 2)
            total = round(subtotal - discount + tax, 2)
            method = random.choices(["cash", "telebirr", "card"], weights=[62, 26, 12])[0]
            paid = total if method != "cash" else round(total + random.choice([0, 0, 10, 20, 50]), 2)
            customer = random.choice(cust_ids) if random.random() < 0.55 else None

            invoice_seq += 1
            inv_no = f"INV-{when.strftime('%Y%m%d')}-{invoice_seq:05d}"
            cur.execute(
                """INSERT INTO invoices(invoice_no,customer_id,cashier_id,subtotal,discount,tax,
                        total,payment_method,amount_paid,change_due,status,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?, 'completed', ?)""",
                (
                    inv_no, customer, random.choice(cashier_ids), subtotal, discount, tax,
                    total, method, paid, round(paid - total, 2),
                    when.strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            iid = cur.lastrowid
            for pid, code, qty, price, line in items:
                cur.execute(
                    """INSERT INTO invoice_items(invoice_id,product_id,product_name,qty,unit_price,line_total)
                       VALUES(?,?,?,?,?,?)""",
                    (iid, pid, dict((p[0], p[1]) for p in PRODUCTS)[code], qty, price, line),
                )
            if customer:
                cur.execute(
                    "UPDATE customers SET loyalty_points = loyalty_points + ? WHERE id = ?",
                    (int(total // 100), customer),
                )

    # --- a few low-stock / out-of-stock situations for the alert demo -----
    for code, qty in [("GR-001", 6), ("CE-001", 4), ("DY-003", 0), ("BE-001", 12), ("SP-002", 8)]:
        cur.execute("UPDATE products SET stock_qty = ? WHERE code = ?", (qty, code))
        cur.execute(
            """INSERT INTO stock_movements(product_id,change_qty,reason,user_id,created_at)
               VALUES(?,?,?,?,?)""",
            (prod_id[code], -qty, "Opening balance adjustment", 2, created),
        )

    conn.commit()
    n_inv = cur.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
    n_items = cur.execute("SELECT COUNT(*) FROM invoice_items").fetchone()[0]
    conn.close()
    print(f"Seeded {len(PRODUCTS)} products, {len(cust_ids)} customers, "
          f"{n_inv} invoices / {n_items} line items over {days} days.")
    print(f"Database: {DB_PATH}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--seed-customers", action="store_true", help="Seed mock customer accounts")
    args = ap.parse_args()
    build(days=args.days, seed_customers=args.seed_customers)
