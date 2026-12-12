CREATE TABLE IF NOT EXISTS customers (
    customer_id bigint PRIMARY KEY CHECK (customer_id > 0),
    customer_name text NOT NULL CHECK (btrim(customer_name) <> ''),
    email text NOT NULL CHECK (btrim(email) <> ''),
    created_at date NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id bigint PRIMARY KEY CHECK (product_id > 0),
    product_name text NOT NULL CHECK (btrim(product_name) <> ''),
    category text NOT NULL CHECK (btrim(category) <> ''),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price >= 0 AND unit_price <> 'NaN')
);

CREATE TABLE IF NOT EXISTS orders (
    order_id bigint PRIMARY KEY CHECK (order_id > 0),
    customer_id bigint NOT NULL REFERENCES customers(customer_id),
    order_date date NOT NULL,
    order_status text NOT NULL CHECK (order_status IN ('completed', 'cancelled'))
);

CREATE TABLE IF NOT EXISTS order_items (
    order_item_id bigint PRIMARY KEY CHECK (order_item_id > 0),
    order_id bigint NOT NULL REFERENCES orders(order_id),
    product_id bigint NOT NULL REFERENCES products(product_id),
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price >= 0 AND unit_price <> 'NaN')
);

CREATE INDEX IF NOT EXISTS orders_customer_idx ON orders(customer_id);
CREATE INDEX IF NOT EXISTS orders_date_idx ON orders(order_date);
CREATE INDEX IF NOT EXISTS items_order_idx ON order_items(order_id);
CREATE INDEX IF NOT EXISTS items_product_idx ON order_items(product_id);
