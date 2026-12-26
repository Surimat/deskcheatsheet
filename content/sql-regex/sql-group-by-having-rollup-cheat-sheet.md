---
title: "SQL GROUP BY, HAVING, ROLLUP & Conditional Aggregation Cheat Sheet"
slug: "sql-group-by-having-rollup-cheat-sheet"
category: "sql-regex"
description: "Master advanced SQL aggregation using GROUP BY, HAVING filters, ROLLUP subtotals, and conditional CASE WHEN metrics for efficient reporting."
date: "2026-12-26"
reading_time: "7 min read"
source: "gemini"
keywords:
  - "SQL GROUP BY"
  - "SQL HAVING clause"
  - "SQL ROLLUP"
  - "conditional aggregation"
  - "COUNT DISTINCT SQL"
pin_highlights:
  - "Master SQL GROUP BY and HAVING clauses instantly"
  - "Build multi-level subtotals using SQL ROLLUP"
  - "Calculate conditional metrics with CASE WHEN"
---

Advanced SQL aggregation allows you to transform raw transactional rows into structured business metrics using multi-level grouping and conditional filtering. This cheat sheet covers the exact syntax, operator execution order, and performance patterns required to write robust analytical queries.

## Core Aggregation Clauses Reference

| Clause / Function | Syntax Example | Description | Execution Phase |
| :--- | :--- | :--- | :--- |
| GROUP BY | `GROUP BY department_id` | Collapses rows into summary groups based on specified columns. | Phase 3 (After WHERE) |
| HAVING | `HAVING SUM(sales) > 10000` | Filters aggregated groups using aggregate function thresholds. | Phase 5 (After GROUP BY) |
| COUNT(DISTINCT) | `COUNT(DISTINCT user_id)` | Counts unique occurrences of non-null values within groups. | Evaluated in SELECT |
| SUM(CASE WHEN) | `SUM(CASE WHEN status='Active' THEN 1 ELSE 0 END)` | Pivots row-level attributes into individual columns conditionally. | Evaluated in SELECT |
| ROLLUP | `GROUP BY ROLLUP (region, country)` | Generates hierarchical subtotals and a grand total row automatically. | Phase 3 (Group Extension) |

## Step-by-Step Implementation Guide

### Step 1: Write Basic GROUP BY and Conditional Aggregations
Combine standard aggregate functions with conditional `CASE WHEN` logic to pivot categorical row data into dedicated summary metrics within a single database pass.

```sql
SELECT 
    department_id,
    COUNT(employee_id) AS total_employees,
    COUNT(DISTINCT project_id) AS active_projects,
    SUM(CASE WHEN employment_type = 'Full-Time' THEN salary ELSE 0 END) AS full_time_payroll,
    SUM(CASE WHEN employment_type = 'Contractor' THEN salary ELSE 0 END) AS contractor_payroll
FROM employees
WHERE hire_date >= '2023-01-01'
GROUP BY department_id;
```

### Step 2: Apply Post-Aggregation Filters with HAVING
Use the `HAVING` clause to filter out summary rows that do not meet your business criteria. Remember that `WHERE` filters individual rows before aggregation, whereas `HAVING` filters aggregated output groups.

```sql
SELECT 
    department_id,
    COUNT(employee_id) AS total_employees,
    AVG(salary) AS average_salary
FROM employees
GROUP BY department_id
HAVING COUNT(employee_id) >= 5 AND AVG(salary) > 75000;
```

### Step 3: Generate Multi-Level Subtotals Using ROLLUP
Deploy the `ROLLUP` extension within your `GROUP BY` clause to automatically compute hierarchical subtotals and an overall grand total without writing complex `UNION` statements.

```sql
SELECT 
    COALESCE(region, 'All Regions') AS region,
    COALESCE(store_type, 'All Store Types') AS store_type,
    SUM(revenue) AS total_revenue
FROM sales_transactions
GROUP BY ROLLUP (region, store_type);
```

## Troubleshooting Common Aggregation Mistakes

| Common Mistake | Root Cause | Correct Approach |
| :--- | :--- | :--- |
| Including non-aggregated columns in SELECT | The column is missing from the `GROUP BY` clause, violating SQL standards. | Add all non-aggregated SELECT columns to the `GROUP BY` clause or wrap them in an aggregate function. |
| Using aggregate functions in the WHERE clause | `WHERE` evaluates before aggregation takes place, rendering functions like `SUM()` invalid. | Move aggregate filter conditions into the `HAVING` clause or use a subquery/CTE. |
| Misinterpreting NULL values in ROLLUP rows | `ROLLUP` outputs `NULL` to represent subtotal and grand total rows, which can look like missing data. | Wrap grouping columns in `COALESCE(column_name, 'Grand Total')` to label rollup rows explicitly. |
| Inefficient COUNT(DISTINCT) performance | `COUNT(DISTINCT)` triggers heavy sort operations on massive datasets, slowing query execution. | Use approximate counting algorithms like `APPROX_COUNT_DISTINCT()` where exact precision is not mandatory. |

> **Pro Tip:** When filtering aggregated datasets, always push static row filters into the `WHERE` clause rather than `HAVING`. Filtering rows prior to aggregation significantly reduces the memory workload of the `GROUP BY` hashing operation.

## Frequently Asked Questions

### What is the execution order of GROUP BY and HAVING?
SQL executes clauses in a strict logical sequence: FROM, WHERE, GROUP BY, HAVING, SELECT, DISTINCT, and ORDER BY. Because `HAVING` executes after `GROUP BY`, it can evaluate aggregate functions like `SUM()` or `COUNT()`, whereas the `WHERE` clause cannot.

### How does ROLLUP differ from CUBE in SQL?
`ROLLUP` generates hierarchical subtotals based on the exact left-to-right order of columns specified in the grouping list. In contrast, `CUBE` generates aggregations for all possible combinations of the specified grouping columns, resulting in a much larger result set.

### Can I nest aggregate functions inside an SQL query?
Standard SQL does not permit direct nesting of aggregate functions (e.g., `SUM(MAX(sales))`) within a single grouping pass. To achieve nested aggregations, you must calculate the first-level aggregate inside a Common Table Expression (CTE) or subquery, then aggregate those results in an outer query.

### Why am I getting a non-grouped column error in my query?
This error occurs when a column appears in your `SELECT` statement but is neither included in the `GROUP BY` clause nor wrapped inside an aggregate function. The database engine cannot determine which specific row's value to display for that column within the grouped summary.
