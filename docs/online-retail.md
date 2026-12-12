# UCI Online Retail

[Chen, D. (2015). Online Retail. UCI Machine Learning Repository](https://doi.org/10.24432/C5BW33).
[Data and license](https://archive.ics.uci.edu/dataset/352/online+retail) ·
[Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/).

The source covers a UK online retailer from December 2010 through 9 December
2011. The final month is incomplete. The source archive stays local. The
figures below are derived by RetailPulse and are independent of the USD demo.

## Reproduce

After the README setup, run the following commands from the checkout root.

```bash
source .venv/bin/activate
python -m retailpulse.uci
docker compose exec -T db psql -U retailpulse -d retailpulse \
  -c 'SELECT * FROM mart.uk_monthly_activity ORDER BY month_start'
```

The first run downloads the published ZIP. To use a local copy, supply
`--archive /path/to/online-retail.zip`. The loader checks SHA-256 before
opening the workbook. It streams rows into PostgreSQL with COPY and requires
541,909 records before commit. Reloading the same archive checks the row count
and inserts zero rows. An upstream revision requires a reviewed checksum change.

```text
f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b
```

## Mapping and interpretation

| Source | Target in uci.invoice_lines | Decision |
|---|---|---|
| Excel row | sheet_row | Stable key within this fixed workbook, including repeated lines |
| InvoiceNo, StockCode | invoice_no, stock_code | Text preserves alphanumeric codes |
| Description, Country | description, country | Retain source labels, including missing descriptions |
| Quantity | quantity | Signed integer retains credits |
| InvoiceDate | invoice_time | Local timestamp, no inferred time zone |
| UnitPrice | unit_price_gbp | Exact numeric, including sub-penny prices |
| CustomerID | customer_id | Nullable, no invented shopper or contact information |

The mart reports **13 calendar months**, **135,080 lines without customer IDs**
and **9,288 lines with a C-prefixed invoice**. These counts may overlap.
The signed sum of quantity times price across all rows is **£9,747,747.934**.
It includes credits and adjustments. It is neither a profit measure nor a
reconstruction of fulfilled orders. No exchange rate or synthetic identity
mapping is applied.

Only aggregate monthly UK results are granted to the optional reporting role.
Raw workbook data, customer IDs and database backups are excluded from Git
and hosted workflow artifacts.
