-- ============================================================
-- 02_seed.sql  –  Realistic sample data for analytics demo
-- ============================================================

-- ── Customers (50 rows) ─────────────────────────────────────
INSERT INTO customers (name, email, city, country, segment) VALUES
('Alice Johnson',    'alice.johnson@example.com',    'New York',      'US', 'Enterprise'),
('Bob Smith',        'bob.smith@example.com',        'Los Angeles',   'US', 'Corporate'),
('Carol White',      'carol.white@example.com',      'Chicago',       'US', 'Consumer'),
('David Brown',      'david.brown@example.com',      'Houston',       'US', 'Enterprise'),
('Eve Davis',        'eve.davis@example.com',         'Phoenix',       'US', 'Consumer'),
('Frank Miller',     'frank.miller@example.com',     'Philadelphia',  'US', 'Corporate'),
('Grace Wilson',     'grace.wilson@example.com',     'San Antonio',   'US', 'Consumer'),
('Henry Moore',      'henry.moore@example.com',      'San Diego',     'US', 'Enterprise'),
('Irene Taylor',     'irene.taylor@example.com',     'Dallas',        'US', 'Corporate'),
('Jack Anderson',    'jack.anderson@example.com',    'San Jose',      'US', 'Consumer'),
('Karen Thomas',     'karen.thomas@example.com',     'Austin',        'US', 'Enterprise'),
('Leo Jackson',      'leo.jackson@example.com',      'Jacksonville',  'US', 'Corporate'),
('Mona Harris',      'mona.harris@example.com',      'Fort Worth',    'US', 'Consumer'),
('Nathan Clark',     'nathan.clark@example.com',     'Columbus',      'US', 'Enterprise'),
('Olivia Lewis',     'olivia.lewis@example.com',     'Charlotte',     'US', 'Consumer'),
('Paul Robinson',    'paul.robinson@example.com',    'San Francisco', 'US', 'Corporate'),
('Quinn Walker',     'quinn.walker@example.com',     'Indianapolis',  'US', 'Consumer'),
('Rachel Hall',      'rachel.hall@example.com',      'Seattle',       'US', 'Enterprise'),
('Steve Allen',      'steve.allen@example.com',      'Denver',        'US', 'Corporate'),
('Tina Young',       'tina.young@example.com',       'Washington',    'US', 'Consumer'),
('Uma King',         'uma.king@example.com',          'Boston',        'US', 'Enterprise'),
('Victor Wright',    'victor.wright@example.com',    'Nashville',     'US', 'Corporate'),
('Wendy Scott',      'wendy.scott@example.com',      'El Paso',       'US', 'Consumer'),
('Xavier Green',     'xavier.green@example.com',     'Detroit',       'US', 'Enterprise'),
('Yolanda Adams',    'yolanda.adams@example.com',    'Memphis',       'US', 'Consumer'),
('Zach Baker',       'zach.baker@example.com',       'Portland',      'US', 'Corporate'),
('Amy Nelson',       'amy.nelson@example.com',       'Las Vegas',     'US', 'Consumer'),
('Brian Carter',     'brian.carter@example.com',     'Louisville',    'US', 'Enterprise'),
('Cindy Mitchell',   'cindy.mitchell@example.com',   'Baltimore',     'US', 'Corporate'),
('Derek Perez',      'derek.perez@example.com',      'Milwaukee',     'US', 'Consumer'),
('Elena Roberts',    'elena.roberts@example.com',    'Albuquerque',   'US', 'Enterprise'),
('Felix Turner',     'felix.turner@example.com',     'Tucson',        'US', 'Corporate'),
('Gina Phillips',    'gina.phillips@example.com',    'Fresno',        'US', 'Consumer'),
('Howard Campbell',  'howard.campbell@example.com',  'Sacramento',    'US', 'Enterprise'),
('Isla Parker',      'isla.parker@example.com',      'Mesa',          'US', 'Consumer'),
('James Evans',      'james.evans@example.com',      'Kansas City',   'US', 'Corporate'),
('Kara Edwards',     'kara.edwards@example.com',     'Atlanta',       'US', 'Enterprise'),
('Liam Collins',     'liam.collins@example.com',     'Omaha',         'US', 'Consumer'),
('Maya Stewart',     'maya.stewart@example.com',     'Raleigh',       'US', 'Corporate'),
('Noah Sanchez',     'noah.sanchez@example.com',     'Miami',         'US', 'Consumer'),
('Ophelia Morris',   'ophelia.morris@example.com',   'Cleveland',     'US', 'Enterprise'),
('Peter Rogers',     'peter.rogers@example.com',     'Tampa',         'US', 'Corporate'),
('Rita Reed',        'rita.reed@example.com',         'New Orleans',   'US', 'Consumer'),
('Sam Cook',         'sam.cook@example.com',          'Pittsburgh',    'US', 'Enterprise'),
('Tara Morgan',      'tara.morgan@example.com',      'St. Louis',     'US', 'Consumer'),
('Ulysses Bell',     'ulysses.bell@example.com',     'Minneapolis',   'US', 'Corporate'),
('Vera Murphy',      'vera.murphy@example.com',      'Oakland',       'US', 'Consumer'),
('Will Bailey',      'will.bailey@example.com',      'Tulsa',         'US', 'Enterprise'),
('Xena Rivera',      'xena.rivera@example.com',      'Arlington',     'US', 'Corporate'),
('Yuri Cooper',      'yuri.cooper@example.com',      'Bakersfield',   'US', 'Consumer');

-- ── Products (30 rows) ──────────────────────────────────────
INSERT INTO products (name, category, sub_category, price, cost, stock) VALUES
-- Electronics
('Laptop Pro 15',        'Electronics', 'Computers',    1299.99, 850.00,  45),
('Laptop Air 13',        'Electronics', 'Computers',     999.99, 650.00,  60),
('Wireless Mouse',       'Electronics', 'Accessories',    29.99,  12.00, 500),
('Mechanical Keyboard',  'Electronics', 'Accessories',    89.99,  40.00, 300),
('USB-C Hub',            'Electronics', 'Accessories',    49.99,  22.00, 200),
('Monitor 27"',          'Electronics', 'Monitors',      449.99, 280.00,  80),
('Monitor 32" 4K',       'Electronics', 'Monitors',      699.99, 420.00,  35),
('Webcam HD',            'Electronics', 'Accessories',    79.99,  35.00, 150),
('Noise Cancelling Headphones', 'Electronics', 'Audio',  249.99, 130.00, 120),
('Portable Speaker',     'Electronics', 'Audio',          59.99,  28.00, 200),
-- Furniture
('Standing Desk',        'Furniture', 'Desks',           599.99, 320.00,  40),
('Ergonomic Chair',      'Furniture', 'Chairs',          449.99, 240.00,  55),
('Bookshelf Oak',        'Furniture', 'Storage',         199.99, 100.00,  70),
('Filing Cabinet',       'Furniture', 'Storage',         149.99,  75.00,  90),
('Conference Table',     'Furniture', 'Tables',          899.99, 500.00,  15),
('Guest Chair',          'Furniture', 'Chairs',          129.99,  65.00, 100),
('Desk Lamp',            'Furniture', 'Lighting',         39.99,  18.00, 250),
('Whiteboard 48x36',     'Furniture', 'Boards',           89.99,  40.00,  80),
-- Office Supplies
('Printer Paper (5000)', 'Office Supplies', 'Paper',      44.99,  25.00, 400),
('Ink Cartridge Set',    'Office Supplies', 'Ink & Toner', 79.99,  45.00, 200),
('Sticky Notes Pack',    'Office Supplies', 'Paper',        9.99,   3.50, 800),
('Binder Clips (100)',   'Office Supplies', 'Fasteners',    7.99,   2.50, 600),
('Ballpoint Pens (50)',  'Office Supplies', 'Writing',     14.99,   5.00, 700),
('Notebooks (12-pack)',  'Office Supplies', 'Paper',       24.99,  10.00, 500),
('Tape Dispenser',       'Office Supplies', 'Tools',        5.99,   2.00, 350),
('Scissors Set',         'Office Supplies', 'Tools',       12.99,   5.50, 300),
('Envelopes (500)',      'Office Supplies', 'Paper',       19.99,   8.00, 450),
('Label Maker',          'Office Supplies', 'Tools',       39.99,  18.00, 150),
('Stapler Heavy Duty',   'Office Supplies', 'Tools',       22.99,  10.00, 250),
('Paper Shredder',       'Office Supplies', 'Equipment',  129.99,  70.00,  60);

-- ── Orders & Order Items (~250 orders spanning 18 months) ───
-- We use generate_series + random to create realistic distribution
DO $$
DECLARE
    v_customer_id  INT;
    v_order_id     INT;
    v_product_id   INT;
    v_product_price NUMERIC(10,2);
    v_order_date   DATE;
    v_ship_mode    VARCHAR(30);
    v_ship_modes   VARCHAR(30)[] := ARRAY['Standard', 'Express', 'Same Day', 'Economy'];
    v_statuses     VARCHAR(20)[] := ARRAY['completed', 'completed', 'completed', 'completed', 'returned', 'cancelled'];
    v_items_count  INT;
    v_quantity     INT;
    v_discount     NUMERIC(4,2);
BEGIN
    FOR i IN 1..300 LOOP
        -- Pick random customer (1-50)
        v_customer_id := floor(random() * 50 + 1)::INT;
        
        -- Random date in the last 18 months
        v_order_date := CURRENT_DATE - (floor(random() * 540) || ' days')::INTERVAL;
        
        -- Random ship mode
        v_ship_mode := v_ship_modes[floor(random() * 4 + 1)::INT];
        
        -- Insert order
        INSERT INTO orders (customer_id, order_date, ship_date, ship_mode, status)
        VALUES (
            v_customer_id,
            v_order_date,
            v_order_date + (floor(random() * 7 + 1))::INT,
            v_ship_mode,
            v_statuses[floor(random() * 6 + 1)::INT]
        )
        RETURNING id INTO v_order_id;
        
        -- Random number of items per order (1-5)
        v_items_count := floor(random() * 5 + 1)::INT;
        
        FOR j IN 1..v_items_count LOOP
            -- Pick random product
            v_product_id := floor(random() * 30 + 1)::INT;
            SELECT price INTO v_product_price FROM products WHERE id = v_product_id;
            
            v_quantity := floor(random() * 10 + 1)::INT;
            
            -- ~30% chance of discount (5-25%)
            IF random() < 0.3 THEN
                v_discount := (floor(random() * 5 + 1)::INT * 5)::NUMERIC / 100;
            ELSE
                v_discount := 0.00;
            END IF;
            
            INSERT INTO order_items (order_id, product_id, quantity, unit_price, discount)
            VALUES (v_order_id, v_product_id, v_quantity, v_product_price, v_discount);
        END LOOP;
    END LOOP;
END $$;

-- ── Quick stats ─────────────────────────────────────────────
DO $$
DECLARE
    r RECORD;
BEGIN
    SELECT
        (SELECT count(*) FROM customers)    AS customers,
        (SELECT count(*) FROM products)     AS products,
        (SELECT count(*) FROM orders)       AS orders,
        (SELECT count(*) FROM order_items)  AS order_items
    INTO r;
    
    RAISE NOTICE 'Seed complete: % customers, % products, % orders, % line items',
        r.customers, r.products, r.orders, r.order_items;
END $$;
