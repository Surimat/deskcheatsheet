---
title: "SQL JOINs Cheat Sheet: INNER, LEFT, RIGHT, FULL & Anti-Join Examples"
slug: "sql-joins-complete-cheat-sheet-examples"
category: "sql-regex"
description: "Master SQL JOINs with this copy-ready cheat sheet covering INNER JOIN, LEFT JOIN, RIGHT JOIN, FULL OUTER JOIN, and anti-join examples plus common pitfalls."
date: "2026-12-26"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "sql joins cheat sheet"
  - "inner join vs left join"
  - "full outer join example"
  - "sql anti join is null"
  - "right join vs left join"
  - "sql join syntax"
pin_highlights:
  - "INNER returns matches only; LEFT keeps every row from your left table."
  - "Build an anti-join with LEFT JOIN and WHERE right_table.id IS NULL."
  - "Filter the preserved table in WHERE; filter the optional table in ON."
---

SQL joins combine rows from two or more tables using a shared key defined in an `ON` clause so you can enrich records, audit missing links, or reconcile datasets in a single query. Use this desk reference to copy exact syntax for `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, `FULL OUTER JOIN`, and anti-joins without guessing which rows survive.

## SQL JOIN Quick-Reference Matrix

| Join Type         | SQL Pattern                                                    | Rows Returned                            | Unmatched Values | Best Use Case                               |
| :---------------- | :------------------------------------------------------------- | :--------------------------------------- | :--------------- | :------------------------------------------ |
| `INNER JOIN`      | `FROM a INNER JOIN b ON a.id = b.a_id`                         | Matching rows from both tables only      | None             | Strict relationships (orders with users)    |
| `LEFT JOIN`       | `FROM a LEFT JOIN b ON a.id = b.a_id`                          | All left rows + matching right rows      | `NULL` on right  | Keep all primary records, add optional info |
| `RIGHT JOIN`      | `FROM a RIGHT JOIN b ON a.id = b.a_id`                         | All right rows + matching left rows      | `NULL` on left   | Rare; usually rewritten as `LEFT JOIN`      |
| `FULL OUTER JOIN` | `FROM a FULL OUTER JOIN b ON a.id = b.a_id`                    | All rows from both tables                | `NULL` on either | Reconciling two lists or snapshots          |
| Left Anti-Join    | `LEFT JOIN b ON a.id = b.a_id WHERE b.a_id IS NULL`            | Left rows with zero matches on the right | `NULL` on right  | Customers with no orders; churn audits      |
| Right Anti-Join   | `RIGHT JOIN b ON a.id = b.a_id WHERE a.id IS NULL`             | Right rows with zero matches on the left | `NULL` on left   | Orphan foreign keys missing a parent row    |
| Full Anti-Join    | `FULL OUTER JOIN b ON ... WHERE a.id IS NULL OR b.a_id IS NULL`| Unmatched rows from either table         | `NULL` on either | Diffing two tables for symmetric gaps       |
| `CROSS JOIN`      | `FROM a CROSS JOIN b` (no `ON` clause)                         | Every pair (`rows(a) * rows(b)`)         | None             | Date grids, color-size variant matrices     |

## Sample Tables Used Below

Examples 1–6 query the same two tables: `customers` (3 rows) and `orders` (4 rows, including orphan `customer_id = 99`).

| customer_id | name  | country |
| ----------: | :---- | :------ |
| 1           | Alice | US      |
| 2           | Ben   | UK      |
| 3           | Cara  | CA      |

| order_id | customer_id | status  | amount |
| -------: | ----------: | :------ | -----: |
| 101      | 1           | paid    | 50.00  |
| 102      | 1           | pending | 30.00  |
| 103      | 2           | paid    | 80.00  |
| 104      | 99          | paid    | 40.00  |

## Step-by-Step SQL JOIN Examples

### 1. Start with `INNER JOIN` for strict matches

Use `INNER JOIN` when every output row must exist in both tables. Against the sample data, this returns **3 rows** (Alice twice, Ben once) and drops Cara and order `104`.

```sql
SELECT
  c.customer_id,
  c.name,
  o.order_id,
  o.status,
  o.amount
FROM customers AS c
INNER JOIN orders AS o
  ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

### 2. Switch to `LEFT JOIN` to preserve every primary row

Use `LEFT JOIN` (synonym for `LEFT OUTER JOIN`) when the left table is your source of truth. This returns **4 rows**: Alice and Ben with their orders, plus Cara with `NULL` values in every `orders` column.

```sql
SELECT
  c.customer_id,
  c.name,
  o.order_id,
  o.status,
  o.amount
FROM customers AS c
LEFT JOIN orders AS o
  ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

### 3. Apply `RIGHT JOIN` when anchoring on the second table

`RIGHT JOIN` mirrors `LEFT JOIN` by keeping every row from the right table (supported in SQLite 3.39.0+, PostgreSQL, MySQL, MariaDB, SQL Server, and Oracle). This returns **4 rows**, including orphan order `104` with `NULL` customer fields. In production SQL, most teams swap table order and write `FROM orders LEFT JOIN customers` for left-to-right readability.

```sql
SELECT
  c.customer_id,
  c.name,
  o.order_id,
  o.status,
  o.amount
FROM customers AS c
RIGHT JOIN orders AS o
  ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

### 4. Reconcile both sides with `FULL OUTER JOIN`

Use `FULL OUTER JOIN` to preserve every matched and unmatched record from both tables in one pass. This returns **5 rows**: the 3 matched orders, Cara (`NULL` order columns), and order `104` (`NULL` customer columns).

```sql
SELECT
  c.customer_id,
  c.name,
  o.order_id,
  o.status,
  o.amount
FROM customers AS c
FULL OUTER JOIN orders AS o
  ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

### 5. Find missing links with a Left Anti-Join (`IS NULL`)

To list customers who have never placed an order, pair `LEFT JOIN` with `IS NULL` in the `WHERE` clause targeting the right table's non-nullable primary key (or the equi-join key). This returns **1 row**: Cara (`customer_id = 3`).

```sql
SELECT
  c.customer_id,
  c.name
FROM customers AS c
LEFT JOIN orders AS o
  ON c.customer_id = o.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

### 6. Isolate all discrepancies with a Full Anti-Join

Filter a `FULL OUTER JOIN` for `IS NULL` on either key to return only records missing a counterpart. Projecting `o.customer_id AS order_customer_id` keeps orphan key `99` visible for debugging. Against the sample tables, this returns **2 rows**: Cara and orphan order `104`.

```sql
SELECT
  c.customer_id,
  c.name,
  o.order_id,
  o.customer_id AS order_customer_id,
  o.amount
FROM customers AS c
FULL OUTER JOIN orders AS o
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL
   OR o.order_id IS NULL
ORDER BY c.customer_id, o.order_id;
```

### 7. Chain multiple `LEFT JOIN` clauses safely

Once you open a `LEFT JOIN`, keep subsequent optional joins as `LEFT JOIN` too (here adding an optional `payments` table keyed by `order_id`). Changing the second join below to `INNER JOIN` would silently drop Cara because her `o.order_id` is `NULL`, as well as any paid order without a matching payment record.

```sql
SELECT
  c.customer_id,
  c.name,
  o.order_id,
  p.paid_at
FROM customers AS c
LEFT JOIN orders AS o
  ON c.customer_id = o.customer_id
  AND o.status = 'paid'
LEFT JOIN payments AS p
  ON o.order_id = p.order_id
ORDER BY c.customer_id, o.order_id;
```

> **Pro Tip:** Put filters for the **optional** table inside the `ON` clause (`LEFT JOIN orders AS o ON c.customer_id = o.customer_id AND o.status = 'paid'`) so unmatched left rows like Cara stay in the result with `NULL`s. Reserve `WHERE` for filtering the preserved left table—or for `IS NULL` checks in an anti-join.

## Troubleshooting & Common JOIN Mistakes

| Symptom / Bug                           | Root Cause                                                   | Fix                                                                               |
| :-------------------------------------- | :----------------------------------------------------------- | :-------------------------------------------------------------------------------- |
| `LEFT JOIN` drops unmatched rows        | Right-table filter placed in `WHERE` (rejects `NULL`s)       | Move the right-table condition into the `ON` clause                               |
| Row count explodes; `SUM()` is inflated | One-to-many or many-to-many join before aggregation          | Pre-aggregate the many-side table in a CTE before joining                         |
| `NOT IN` anti-join returns zero rows    | Subquery contains at least one `NULL` value                  | Replace with `LEFT JOIN ... WHERE key IS NULL` or `NOT EXISTS`                    |
| Syntax error on `FULL OUTER JOIN`       | Engine lacks native support (MySQL, MariaDB, SQLite < 3.39)  | Emulate using `LEFT JOIN` + `UNION ALL` + `RIGHT JOIN ... WHERE a.id IS NULL`     |
| `Ambiguous column name` error           | Unqualified column exists in both joined tables              | Prefix every column with its table alias (`c.customer_id`, `o.customer_id`)       |
| Rows fail to match on `NULL` keys       | `NULL = NULL` evaluates to `UNKNOWN`, never `TRUE`           | Use `IS NOT DISTINCT FROM` (Postgres, Snowflake, SQL Server 2022+, SQLite 3.39+) or `<=>` (MySQL/MariaDB) |

## Frequently Asked Questions

### What is the difference between putting a filter in ON versus WHERE?

Conditions in `ON` run while matching rows between tables, so an unmatched left row still survives a `LEFT JOIN` with `NULL` padding (for example, keeping Cara while ignoring pending orders). Conditions in `WHERE` run after the join finishes; filtering `WHERE o.status = 'paid'` drops Cara because `NULL = 'paid'` is not true.

### Is LEFT JOIN ... IS NULL better than NOT EXISTS for an anti-join?

For simple equi-joins on modern optimizers (PostgreSQL, SQL Server, Oracle, MySQL 8+), both typically compile to the same anti-join plan and return identical rows. `NOT EXISTS` is often preferred for complex or non-equi predicates because it expresses anti-join intent directly and short-circuits on the first match, avoiding unnecessary intermediate row expansion before filtering.

### How do I run a FULL OUTER JOIN in MySQL or MariaDB?

MySQL and MariaDB lack native `FULL OUTER JOIN` syntax, so combine a `LEFT JOIN` with an anti-joined `RIGHT JOIN` using `UNION ALL`. Because `NULL = o.customer_id` is never true, `WHERE c.customer_id IS NULL` restricts the second branch strictly to unmatched right-side rows—preventing overlap while preserving any legitimate duplicate matches:

```sql
SELECT c.customer_id, c.name, o.order_id, o.amount
FROM customers AS c
LEFT JOIN orders AS o ON c.customer_id = o.customer_id
UNION ALL
SELECT c.customer_id, c.name, o.order_id, o.amount
FROM customers AS c
RIGHT JOIN orders AS o ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

### Why did my JOIN duplicate rows and inflate SUM() or COUNT() results?

Each left row repeats once for every matching row on the right, so joining a customer with two orders produces two rows—doubling any customer-level metric such as `credit_limit`. Aggregate the many-side table in a subquery or CTE grouped by the join key first, then join the single-row-per-key summary back.
