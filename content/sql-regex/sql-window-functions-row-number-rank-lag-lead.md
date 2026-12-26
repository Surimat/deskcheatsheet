---
title: "SQL Window Functions Cheat Sheet: ROW_NUMBER, RANK, LAG & Running Totals"
slug: "sql-window-functions-row-number-rank-lag-lead"
category: "sql-regex"
description: "Master SQL window functions quickly with this cheat sheet covering OVER, PARTITION BY, ROW_NUMBER, DENSE_RANK, LAG, and running totals."
date: "2026-12-26"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "sql window functions"
  - "row_number partition by"
  - "sql lag function"
  - "sql dense rank"
  - "running totals sql"
pin_highlights:
  - "Master ROW_NUMBER and RANK with PARTITION BY"
  - "Compute running totals using OVER and ORDER BY"
  - "Compare rows efficiently with LAG and LEAD"
---

SQL window functions perform calculations across a set of table rows that are related to the current row, preserving individual row identities instead of collapsing them. They are essential for advanced data analysis across PostgreSQL, MySQL, SQL Server, and Snowflake. ## Quick Reference Table

| Function | Syntax Example | Description |
| :--- | :--- | :--- |
| ROW_NUMBER | `ROW_NUMBER() OVER (PARTITION BY col1 ORDER BY col2)` | Assigns a unique sequential integer to rows within a partition. |
| RANK | `RANK() OVER (PARTITION BY col1 ORDER BY col2)` | Assigns rank with numerical gaps for tie values. |
| DENSE_RANK | `DENSE_RANK() OVER (PARTITION BY col1 ORDER BY col2)` | Assigns rank without numerical gaps for tie values. |
| LAG | `LAG(col1, 1, 0) OVER (PARTITION BY col2 ORDER BY col3)` | Accesses data from a preceding row in the same result set. |
| SUM (Running) | `SUM(col1) OVER (PARTITION BY col2 ORDER BY col3)` | Calculates a running total or cumulative sum. |

## Step-by-Step Implementation Guide

Follow these sequential steps to build and execute complex analytic queries using window functions in standard SQL database engines.

1. Define your base dataset and identify the grouping requirements. Determine which columns require partitioning using the `PARTITION BY` clause to segment the data into logical subsets.

```sql
SELECT department_id, employee_name, salary
FROM employees;
```

2. Append the `OVER (` clause to your selected analytic function. This clause defines the window frame and sorting order over which the function operates.

```sql
SELECT 
    department_id,
    employee_name,
    salary,
    ROW_NUMBER() OVER (
        PARTITION BY department_id 
        ORDER BY salary DESC
    ) as emp_rank
FROM employees;
```

3. Handle tie scores using robust ranking alternatives. When employees share the exact same salary, use `DENSE_RANK()` to ensure ranking continuity without skipping sequence numbers.

```sql
SELECT 
    department_id,
    salary,
    DENSE_RANK() OVER (
        PARTITION BY department_id 
        ORDER BY salary DESC
    ) as dense_emp_rank
FROM employees;
```

4. Perform historical row comparisons using offset functions. Use `LAG(` to pull values from preceding rows to calculate period-over-period differences accurately.

```sql
SELECT 
    order_date,
    revenue,
    LAG(revenue, 1) OVER (ORDER BY order_date) as prev_day_revenue,
    revenue - LAG(revenue, 1) OVER (ORDER BY order_date) as revenue_diff
FROM daily_sales;
```

5. Calculate running totals by combining aggregate functions with explicit frame specifications. Ensure your `ORDER BY` clause inside the `OVER (` block is strictly defined to compute cumulative metrics correctly.

```sql
SELECT 
    transaction_date,
    amount,
    SUM(amount) OVER (
        PARTITION BY account_id 
        ORDER BY transaction_date 
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) as running_total
FROM transactions;
```

## Troubleshooting Common Mistakes

| Common Mistake | Root Cause | Correct Approach |
| :--- | :--- | :--- |
| Using window functions in WHERE | Window functions execute after the WHERE clause in logical query processing. | Wrap your query in a Common Table Expression (CTE) or subquery and filter the window function column in the outer SELECT. |
| Missing ORDER BY in running totals | Without an explicit ORDER BY inside OVER, the database defaults to unordered sets, breaking the running sum. | Always specify `ORDER BY sort_column` inside the `OVER (` clause when calculating running totals. |
| Confusing RANK and DENSE_RANK | RANK leaves gaps in sequential numbering when ties occur; DENSE_RANK does not. | Choose `DENSE_RANK()` when continuous sequential ordering is required despite duplicate values. |

> **Pro Tip:** You can reference multiple distinct window configurations within a single SELECT statement without repeating the `OVER` clause definitions by naming your window specifications using the `WINDOW` clause at the end of your query.

## Frequently Asked Questions

### Can I use window functions with GROUP BY clauses?
Yes, but the window function operates on the aggregated result set produced by the `GROUP BY` clause. The aggregation occurs first, and the window function evaluates the resulting summary rows.

### What is the difference between ROW_NUMBER, RANK, and DENSE_RANK?
`ROW_NUMBER()` assigns a unique number to every row regardless of ties. `RANK()` assigns the same rank to tied rows and leaves numerical gaps for subsequent ranks. `DENSE_RANK()` assigns the same rank to tied rows without leaving gaps.

### Why am I getting an error when filtering by a window function in the WHERE clause?
SQL logical query processing evaluates `WHERE` clauses before window functions. To filter based on a window function result, you must place your query inside a CTE or derived table and apply the filter in the outer query.

### How do I compute a running total without partitioning?
Omit the `PARTITION BY` clause entirely inside the `OVER (` block and provide only an `ORDER BY` clause, such as `SUM(amount) OVER (ORDER BY transaction_date)`.
