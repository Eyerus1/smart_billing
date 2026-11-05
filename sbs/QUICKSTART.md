# How to run the Smart Billing System in your browser

The system starts with a **completely empty database**. There are no demo accounts,
no sample products and no sample sales. Every account, product and transaction in the
system is created by a person using the interface.

---

## Step 1 — Install Python (one time)

**Windows**

1. Go to <https://www.python.org/downloads/windows/> and download the latest
   *Python 3.12* (or 3.11) 64-bit installer.
2. Run it and **tick “Add python.exe to PATH”** at the bottom of the first screen
   before pressing *Install Now*. This tick is easy to miss and everything else fails
   without it.
3. Close any open terminal, then verify — open *Command Prompt* and type:

```
python --version
```

You should see something like `Python 3.12.4`.

**Ubuntu / Debian**

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv
python3 --version
```

---

## Step 2 — Unzip the project

Extract `smart_billing_system.zip` so that you have a folder containing `app.py`.
For example `C:\Users\YourName\Desktop\smart_billing_system` (Windows) or
`~/smart_billing_system` (Linux).

Open a terminal **inside that folder**:

* Windows: open the folder in File Explorer, click the address bar, type `cmd`, press Enter.
* Linux: `cd ~/smart_billing_system`

Confirm you are in the right place — this command must list `app.py`:

```
dir          (Windows)
ls           (Linux / macOS)
```

---

## Step 3 — Install the two dependencies (one time)

Windows:

```
python -m pip install -r requirements.txt
```

Linux / macOS:

```bash
python3 -m pip install -r requirements.txt
```

If `pip` complains that it cannot find a matching distribution, your Python is older
than 3.10 — install a newer one and repeat Step 1.

---

## Step 4 — Start the server

Windows:

```
python app.py
```

Linux / macOS:

```bash
python3 app.py
```

You should see:

```
 * Running on http://127.0.0.1:5000
 * Press CTRL+C to quit
```

Leave this window open. **Closing it stops the system.** To stop it yourself, press
`Ctrl + C`.

The database file `data/smart_billing.db` is created automatically on first start —
empty, with the tables and nothing in them.

---

## Step 5 — Open the browser

Go to:

```
http://127.0.0.1:5000
```

Because no administrator exists yet, the system sends you straight to the
**first-time setup** page.

---

## Step 6 — Create the administrator account

Fill in the form on `/setup`:

| Field | Example |
|---|---|
| Username | `owner` |
| Full name | `Store Owner` |
| E-mail | `owner@store.com` |
| Password | at least 8 characters |

Press **Create administrator**.

This form is available **only once**. As soon as one administrator exists it returns
“The system is already configured”, so nobody can use it to take over a running system.

---

## Step 7 — Set up the store

Sign in with the administrator account. You land on **Administration**.

1. **Settings** → enter the store name, address, phone, currency (e.g. `ETB`), VAT
   rate (Ethiopia: `15`), supplier lead time and service level → **Save settings**.
   These values appear on every receipt and drive the tax and reorder calculations.
2. **Users & roles** → create the staff who will operate the till:

| Username | Role | Purpose |
|---|---|---|
| `cashier1` | Cashier | Uses the point of sale all day |
| `manager1` | Manager | Sees reports, forecasts and the reorder plan |

Give each one a password of 8+ characters. Do **not** share one account between
several people — the audit trail records who did what.

3. **Products** → add your real products: code, name, category, unit, selling price,
   cost price, reorder level, opening stock. `Products → New product`. Nothing is
   pre-filled, so add at least one product before trying to sell.

---

## Step 8 — A customer creates their own account

This is the part that answers “each customer should have its own account”.

On the sign-in page, a customer clicks **Create your account** (or goes to
`http://127.0.0.1:5000/signup`) and registers with:

* full name
* e-mail address — **this becomes their sign-in name**
* phone and address (optional)
* password, entered twice

On success the system creates **two linked records**: a row in `customers` (their
loyalty account, with a code like `CUS-0001`) and a row in `users` with role
`customer`, joined by `users.customer_id`. They then sign in at `/login` using their
e-mail address and password.

Rules enforced by the server, verified by the test suite:

* an e-mail address can be registered **once** — a second attempt is refused;
* signing in is possible **only** for an account that has been registered;
* a customer sees **only their own** purchase history, loyalty points and receipts.
  Requesting another customer's receipt returns **403 Forbidden**;
* a customer cannot open the point of sale, the reports or the administration pages.

---

## Step 9 — Day-to-day operation

1. **Cashier signs in** → lands directly on **Billing / POS**.
2. Search a product by name, code or category → **Add**.
3. Adjust quantity in the bill, apply a discount if allowed.
4. Choose the customer from the drop-down if the buyer has an account (this links the
   sale to their history and credits loyalty points; otherwise leave *Walk-in*).
5. Choose the payment method, type the amount received, press
   **Complete sale & print receipt**.
6. The receipt opens; **Print / save as PDF** prints it or saves it as a PDF.

Stock is reduced, the stock-movement log gets a row, loyalty points are credited and
the audit trail records the sale — all inside the same transaction as the invoice.

---

## Step 10 — Where the AI features appear

They need trading history before they produce anything meaningful, so the panels say
“not enough history” on day one and improve as you ring up sales.

* **AI Insights** (`/ai`, manager or administrator): pick a product → its 60-day
  history, a forecast for the next 7/14/30 days with a 90 % interval, model
  confidence, and the replenishment plan for every product.
* **Dashboard** (`/dashboard`): revenue trend, category mix, top sellers, a 7-day
  revenue forecast, reorder alerts.
* **POS recommendations**: after you add a few items, “Recommended for this basket”
  suggests add-ons ranked by market-basket lift.
* **Inventory** (`/inventory`): each product's forecast-driven reorder point, days of
  cover, and a suggested order quantity you can receive with one click.

Give it roughly two to four weeks of real transactions (or a few hundred sales) before
the numbers become useful. A forecast on three transactions is arithmetic, not insight.

---

## Useful commands

```bash
python3 manage.py status        # row counts; says whether setup is done
python3 manage.py create-admin  # create an administrator from the terminal instead of the browser
python3 manage.py create-staff  # create a manager or cashier account
python3 manage.py reset-db      # delete ALL data and start again from empty
python3 test_routes.py          # 60+ automated checks; wipes the database first
```

`create-admin` is the fallback if you ever lose the administrator password and cannot
use the forgot-password form.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `'python' is not recognized` | PATH not set at install | Reinstall Python and tick “Add to PATH”, or use `py app.py` on Windows |
| `No module named flask` | Dependencies not installed | `python -m pip install -r requirements.txt` |
| `Address already in use` | Port 5000 busy | `python app.py` uses a free port if you set `PORT`, e.g. `set PORT=5001` (Windows) / `PORT=5001 python3 app.py` |
| Browser shows “site can't be reached” | Server window closed | Restart `python app.py` and keep the window open |
| Every page redirects to setup | No administrator yet | Complete Step 6 |
| “Insufficient stock” at checkout | Stock is genuinely 0 | Add stock under **Inventory → Receive**, or edit the product |
| Products list is empty | Nothing has been entered | Add products in Step 7 — this is by design |

---

## What is not included, on purpose

* No demo users, no demo password.
* No sample products, no sample sales, no sample customers.
* No `.db` file with rows in it — the file is created empty on first start.

If you want a demo dataset for a presentation, generate your own by entering real
products and ringing up sales, or ask and a separate optional script can be supplied —
it is deliberately not part of the delivered system.
