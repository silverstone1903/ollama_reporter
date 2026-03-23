-- ── Customers ───────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS customers (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(120)  NOT NULL,
    email       VARCHAR(200)  UNIQUE NOT NULL,
    city        VARCHAR(80),
    country     VARCHAR(60)   DEFAULT 'US',
    segment     VARCHAR(30)   CHECK (segment IN ('Consumer', 'Corporate', 'Enterprise')),
    created_at  TIMESTAMP     DEFAULT NOW()
);

COMMENT ON TABLE  customers            IS 'Customer master data';
COMMENT ON COLUMN customers.segment    IS 'Business segment: Consumer, Corporate, or Enterprise';

-- ── Products ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS products (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(150)  NOT NULL,
    category    VARCHAR(60)   NOT NULL,
    sub_category VARCHAR(60),
    price       NUMERIC(10,2) NOT NULL CHECK (price >= 0),
    cost        NUMERIC(10,2) NOT NULL CHECK (cost >= 0),
    stock       INT           DEFAULT 0 CHECK (stock >= 0),
    is_active   BOOLEAN       DEFAULT TRUE,
    created_at  TIMESTAMP     DEFAULT NOW()
);

COMMENT ON TABLE  products              IS 'Product catalog';
COMMENT ON COLUMN products.category     IS 'Top-level category (e.g. Electronics, Furniture, Office Supplies)';
COMMENT ON COLUMN products.sub_category IS 'Sub-category within the top-level category';

-- ── Orders ──────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS orders (
    id           SERIAL PRIMARY KEY,
    customer_id  INT           NOT NULL REFERENCES customers(id),
    order_date   DATE          NOT NULL DEFAULT CURRENT_DATE,
    ship_date    DATE,
    ship_mode    VARCHAR(30)   CHECK (ship_mode IN ('Standard', 'Express', 'Same Day', 'Economy')),
    status       VARCHAR(20)   DEFAULT 'completed' CHECK (status IN ('pending', 'completed', 'returned', 'cancelled')),
    created_at   TIMESTAMP     DEFAULT NOW()
);

COMMENT ON TABLE orders IS 'Order header – one row per order';

-- ── Order Items (line items) ────────────────────────────────
CREATE TABLE IF NOT EXISTS order_items (
    id          SERIAL PRIMARY KEY,
    order_id    INT           NOT NULL REFERENCES orders(id),
    product_id  INT           NOT NULL REFERENCES products(id),
    quantity    INT           NOT NULL CHECK (quantity > 0),
    unit_price  NUMERIC(10,2) NOT NULL,
    discount    NUMERIC(4,2)  DEFAULT 0.00 CHECK (discount >= 0 AND discount <= 1),
    total_price NUMERIC(12,2) GENERATED ALWAYS AS (quantity * unit_price * (1 - discount)) STORED
);

COMMENT ON TABLE  order_items             IS 'Line items belonging to an order';
COMMENT ON COLUMN order_items.discount    IS 'Fractional discount 0.00–1.00 (e.g. 0.15 = 15 %)';
COMMENT ON COLUMN order_items.total_price IS 'Auto-computed: quantity * unit_price * (1 - discount)';

-- ── Indexes for common query patterns ───────────────────────
CREATE INDEX IF NOT EXISTS idx_orders_customer   ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_date       ON orders(order_date);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
