# Engineering decisions and interview practice

## A two-minute walkthrough

1. Start with the [input contract](data-dictionary.md). A row in orders describes
   a basket, while a row in order_items describes one product line. Joining them
   repeats the order header. Count orders before joining or count distinct keys.
2. Show order 10003 in the sample. It has a negative quantity, a product whose
   price failed validation, and an otherwise valid line. Loading just the valid
   line would understate the order. The pipeline quarantines all three and the
   header, preserving the original values for investigation.
3. Compare the [first load](examples/first-load.json) and [retry](examples/retry.json).
   A primary key stops duplicate inserts, but does not tell you whether the
   conflicting row is identical. Comparing values first lets the pipeline
   distinguish a safe retry from a correction that needs review.
4. Open [average order value](../sql/analytics/06_average_order_value.sql).
   Summing by order before averaging gives every basket the same weight.
   Check the result against $3,451,974.87 divided by 9,500 completed orders.

## Questions to practice

**Why Python and SQL together?** Python preserves the files, checks their shape
and explains specific input problems. Pandas gives every record named fields
and writes clean and rejected tables. PostgreSQL enforces relationships on
every write and aggregates committed transactions with SQL.

**How is money represented?** Decimal avoids binary floating-point rounding
during parsing. PostgreSQL stores exact cents. A line's stored unit price
includes the discount. The catalog price cannot reconstruct the sale.

**What if the database disconnects mid-load?** All inserts are inside one
transaction. A failed transaction rolls back. If the network drops at commit,
the client may not know the outcome. Retry the identical source and reconcile
the database counts. Filesystem reports and database commits are separate.

**How do you test business logic?** The integration suite sums completed CSV
lines independently with Decimal. It compares the result to SQL totals by
month and category. It also simulates a month with cancelled orders only.
A golden CSV catches output changes, but could preserve a calculation error,
so the independent checks matter.

**What would you improve next?** Prioritize changes by the failure they prevent.

| Priority | Trigger | Proposed improvement | Acceptance check |
|---|---|---|---|
| 1 | Orders can later be refunded or cancelled | Store dated status events and return lines with stable source IDs | Replaying a refund changes net revenue only once |
| 2 | Handling real customer data | Separate loader and analyst roles, remove contact fields from exports, set retention and backup rules | Analysts cannot query emails and a restore drill reconciles totals |
| 3 | Scheduled runs | Add a batch ledger with file hashes and commit state, plus failure notifications | A failed report write can be reconciled with its committed batch |
| 4 | Schema changes | Version migrations and test upgrades on a populated copy | Prior data survives the migration and all ten queries still execute |
| 5 | Input exceeds available memory | Stream chunks into staging tables using PostgreSQL COPY and validate across chunks | Duplicates spanning chunks are detected and peak memory is bounded |
| 6 | More sources or contributors | Enforce the CSV contract in adapters and run tests on pull requests | An incompatible source or a failing test blocks integration |

These are future extensions. The current demo runs locally with one application
role and a Python process, keeping each transformation easy to inspect.
