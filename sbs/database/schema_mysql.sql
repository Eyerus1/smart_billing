-- Smart Billing System — MySQL 8.0 schema
-- Mirrors db.py (SQLite) 1:1 for multi-user deployment, per Section 3.5.
-- Charset utf8mb4; InnoDB; FK enforced.

CREATE DATABASE IF NOT EXISTS smart_billing
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smart_billing;

CREATE TABLE users (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(50)  NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  full_name     VARCHAR(100) NOT NULL,
  role          ENUM('admin','manager','cashier','customer') NOT NULL,
  email         VARCHAR(120),
  phone         VARCHAR(30),
  customer_id   INT NULL,
  status        ENUM('active','disabled') NOT NULL DEFAULT 'active',
  reset_code    VARCHAR(10) NULL,
  created_at    DATETIME NOT NULL,
  INDEX idx_users_role (role)
) ENGINE=InnoDB;

CREATE TABLE categories (
  id   INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(80) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE products (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  code          VARCHAR(30) NOT NULL UNIQUE,
  name          VARCHAR(120) NOT NULL,
  category_id   INT NULL,
  unit          VARCHAR(20) DEFAULT 'pcs',
  unit_price    DECIMAL(12,2) NOT NULL,
  cost_price    DECIMAL(12,2) DEFAULT 0,
  reorder_level INT DEFAULT 10,
  stock_qty     INT NOT NULL DEFAULT 0,
  status        ENUM('active','inactive') NOT NULL DEFAULT 'active',
  created_at    DATETIME NOT NULL,
  CONSTRAINT fk_product_category FOREIGN KEY (category_id) REFERENCES categories(id),
  INDEX idx_products_name (name),
  INDEX idx_products_stock (stock_qty)
) ENGINE=InnoDB;

CREATE TABLE customers (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  code           VARCHAR(20) NOT NULL UNIQUE,
  name           VARCHAR(120) NOT NULL,
  phone          VARCHAR(30),
  email          VARCHAR(120),
  address        VARCHAR(200),
  loyalty_points INT NOT NULL DEFAULT 0,
  created_at     DATETIME NOT NULL,
  INDEX idx_customers_phone (phone)
) ENGINE=InnoDB;

ALTER TABLE users
  ADD CONSTRAINT fk_user_customer FOREIGN KEY (customer_id) REFERENCES customers(id);

CREATE TABLE invoices (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  invoice_no     VARCHAR(30) NOT NULL UNIQUE,
  customer_id    INT NULL,
  cashier_id     INT NULL,
  subtotal       DECIMAL(12,2) NOT NULL,
  discount       DECIMAL(12,2) NOT NULL DEFAULT 0,
  tax            DECIMAL(12,2) NOT NULL DEFAULT 0,
  total          DECIMAL(12,2) NOT NULL,
  payment_method ENUM('cash','telebirr','card') NOT NULL,
  amount_paid    DECIMAL(12,2) NOT NULL,
  change_due     DECIMAL(12,2) NOT NULL DEFAULT 0,
  status         ENUM('completed','voided') NOT NULL DEFAULT 'completed',
  created_at     DATETIME NOT NULL,
  CONSTRAINT fk_invoice_customer FOREIGN KEY (customer_id) REFERENCES customers(id),
  CONSTRAINT fk_invoice_cashier  FOREIGN KEY (cashier_id)  REFERENCES users(id),
  INDEX idx_invoice_date (created_at),
  INDEX idx_invoice_customer (customer_id)
) ENGINE=InnoDB;

CREATE TABLE invoice_items (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  invoice_id   INT NOT NULL,
  product_id   INT NOT NULL,
  product_name VARCHAR(120) NOT NULL,
  qty          INT NOT NULL,
  unit_price   DECIMAL(12,2) NOT NULL,
  line_total   DECIMAL(12,2) NOT NULL,
  CONSTRAINT fk_item_invoice FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE,
  CONSTRAINT fk_item_product FOREIGN KEY (product_id) REFERENCES products(id),
  INDEX idx_item_product (product_id),
  CONSTRAINT chk_qty_positive CHECK (qty > 0)
) ENGINE=InnoDB;

CREATE TABLE stock_movements (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  product_id INT NOT NULL,
  change_qty INT NOT NULL,
  reason     VARCHAR(120) NOT NULL,
  user_id    INT NULL,
  created_at DATETIME NOT NULL,
  CONSTRAINT fk_movement_product FOREIGN KEY (product_id) REFERENCES products(id),
  CONSTRAINT fk_movement_user    FOREIGN KEY (user_id)    REFERENCES users(id),
  INDEX idx_movement_product (product_id)
) ENGINE=InnoDB;

CREATE TABLE settings (
  `key` VARCHAR(50) PRIMARY KEY,
  value VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE audit_log (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  user_id    INT NULL,
  username   VARCHAR(50),
  action     VARCHAR(40) NOT NULL,
  detail     VARCHAR(255),
  created_at DATETIME NOT NULL,
  INDEX idx_audit_action (action)
) ENGINE=InnoDB;

-- Reporting views (used by Chapter 5 figures)
CREATE OR REPLACE VIEW v_daily_sales AS
SELECT DATE(created_at) AS day,
       COUNT(*)         AS invoices,
       SUM(total)       AS revenue,
       SUM(discount)    AS discount,
       SUM(tax)         AS tax
FROM invoices
WHERE status = 'completed'
GROUP BY DATE(created_at);

CREATE OR REPLACE VIEW v_product_sales AS
SELECT p.id, p.code, p.name, c.name AS category,
       COALESCE(SUM(it.qty), 0)        AS units_sold,
       COALESCE(SUM(it.line_total), 0) AS revenue,
       COALESCE(SUM(it.qty * (it.unit_price - p.cost_price)), 0) AS gross_profit
FROM products p
LEFT JOIN categories c   ON c.id = p.category_id
LEFT JOIN invoice_items it ON it.product_id = p.id
LEFT JOIN invoices i     ON i.id = it.invoice_id AND i.status = 'completed'
GROUP BY p.id;

CREATE OR REPLACE VIEW v_stock_status AS
SELECT p.id, p.code, p.name, p.stock_qty, p.reorder_level,
       (p.stock_qty * p.unit_price) AS stock_value,
       CASE WHEN p.stock_qty = 0 THEN 'out'
            WHEN p.stock_qty <= p.reorder_level THEN 'low'
            ELSE 'ok' END AS status
FROM products p
WHERE p.status = 'active';
