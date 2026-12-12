-- Signed value for one UK trading day. Half-open bounds preserve index access.
SELECT SUM(quantity * unit_price_gbp) AS signed_value_gbp
FROM uci.invoice_lines
WHERE invoice_time >= DATE '2011-11-01' AND invoice_time < DATE '2011-11-02';
