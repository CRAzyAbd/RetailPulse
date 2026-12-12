-- Optional, after migrations, on a dedicated cluster. No credentials or memberships.
DO $roles$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='retailpulse_reader') THEN
        CREATE ROLE retailpulse_reader NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='retailpulse_loader') THEN
        CREATE ROLE retailpulse_loader NOLOGIN;
    END IF;
    IF EXISTS (SELECT FROM pg_roles WHERE rolname IN ('retailpulse_reader','retailpulse_loader')
               AND (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls)) THEN
        RAISE EXCEPTION 'Incompatible RetailPulse role already exists';
    END IF;
END
$roles$;

GRANT USAGE ON SCHEMA mart TO retailpulse_reader;
GRANT SELECT ON mart.category_sales, mart.monthly_sales, mart.uk_monthly_activity
    TO retailpulse_reader;

GRANT USAGE ON SCHEMA public, warehouse TO retailpulse_loader;
GRANT SELECT ON schema_migrations, order_history, current_orders, net_items,
    warehouse.fact_sales, warehouse.dim_product TO retailpulse_loader;
GRANT SELECT, INSERT ON customers, products, orders, order_items, order_status_events,
    refunds, product_changes, batch_runs TO retailpulse_loader;
GRANT UPDATE (inserted) ON batch_runs TO retailpulse_loader;
