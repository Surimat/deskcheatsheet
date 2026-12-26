---
title: "Google Sheets QUERY Function Cheat Sheet: SELECT, WHERE, GROUP BY"
slug: "google-sheets-query-function-complete-cheat-sheet"
category: "google-sheets"
description: "Master the Google Sheets QUERY function with copy-ready examples of SELECT, WHERE, GROUP BY, and ORDER BY clauses for rapid data manipulation."
date: "2026-12-26"
reading_time: "7 min read"
source: "gemini"
keywords:
  - "google sheets query function"
  - "query function cheat sheet"
  - "google sheets sql query"
  - "query select where group by"
  - "google sheets query syntax"
pin_highlights:
  - "Master Google Sheets QUERY function syntax instantly"
  - "Combine SELECT, WHERE, and GROUP BY clauses seamlessly"
  - "Copy-ready SQL-like formulas for advanced data analysis"
---

The Google Sheets QUERY function brings the power of database querying directly into your spreadsheets using a specialized variant of the Google Visualization API Query Language. By harnessing SQL-like syntax, you can filter, sort, aggregate, and transform massive ranges without writing complex, nested formulas.

## Quick Reference: Core QUERY Clauses

The QUERY function relies on a strict clause order. Below is a reference table outlining the primary clauses, their syntax purposes, and practical usage examples within Google Sheets.

| Clause | Purpose | Syntax Example | Description |
| :--- | :--- | :--- | :--- |
| `=QUERY(` | Initiates the query engine | `=QUERY(A1:D100, "SELECT...")` | Wraps the source data range and query string. |
| `SELECT` | Chooses specific columns | `"SELECT A, B, C"` | Specifies which columns to return and their display order. |
| `WHERE` | Filters rows based on criteria | `"WHERE B > 100"` | Restricts output rows matching logical conditions. |
| `GROUP BY` | Aggregates data by categories | `"GROUP BY A"` | Groups rows for aggregate functions like SUM or COUNT. |
| `ORDER BY` | Sorts the final output | `"ORDER BY C DESC"` | Sorts the resulting dataset ascending or descending. |

## Step 1: Basic SELECT and WHERE Filtering

The fundamental building block of any query is the `=QUERY(` function paired with the `SELECT` and `WHERE` clauses. This setup allows you to extract exact columns while filtering out irrelevant rows based on numeric values, text strings, or dates.

```excel
=QUERY(A1:E500, "SELECT A, B, D WHERE C = 'Completed' AND D >= 500", 1)
```

### How to Apply This Formula:
1. Ensure your source range includes a header row, which is handled by the `1` at the end of the formula.
2. Wrap your entire query string in double quotes.
3. Note that text comparisons in `WHERE` clauses require single quotes inside the double-quoted string.
4. Press Enter to instantly populate the dynamic results array.

## Step 2: Aggregating Data with GROUP BY and SUM

When you need to summarize large datasets, combining `SELECT` with `GROUP BY` and an aggregation function (such as `SUM`, `AVG`, `COUNT`, `MAX`, or `MIN`) replaces cumbersome pivot tables with a single formula.

```excel
=QUERY(A1:E500, "SELECT A, SUM(D) WHERE B IS NOT NULL GROUP BY A LABEL SUM(D) 'Total Revenue'", 1)
```

> **Pro Tip:** Always use the `LABEL` clause within your query string to clean up automatically generated header names like `sum(D)` into professional presentation-ready labels like `Total Revenue`.

## Step 3: Sorting and Limiting Output with ORDER BY

Sorting data dynamically is effortless when you append the `ORDER BY` clause. You can sort by any column included in your `SELECT` statement and restrict the volume of returned rows using `LIMIT`.

```excel
=QUERY(A1:E500, "SELECT A, B, D WHERE C = 'Active' ORDER BY D DESC LIMIT 10", 1)
```

### Execution Steps:
1. Define your data range `A1:E500` as the first argument.
2. Write the `SELECT` columns followed by your `WHERE` filter condition.
3. Add `ORDER BY` paired with `DESC` for descending order or `ASC` for ascending order.
4. Append `LIMIT 10` to display strictly the top 10 matching records.

## Frequently Asked Questions

### Question? What is the correct syntax for the main function wrapper?
The core function wrapper is `=QUERY(data, query, [headers])`. The data argument is your range, the query argument contains clauses like SELECT and WHERE enclosed in quotes, and the optional headers argument specifies how many header rows to skip.

### Question? How do I filter by date values in a WHERE clause?
Dates in Google Sheets queries require a specific date literal format. You must use the `date 'YYYY-MM-DD'` syntax within your `WHERE` condition, for example: `"WHERE C > date '2023-01-01'"`.

### Question? Why is my QUERY function returning a #VALUE! error?
A `#VALUE!` error usually indicates a type mismatch in your `WHERE` clause, such as comparing a text string to a numeric column, or trying to perform mathematical operations on mixed-type data ranges.

### Question? Can I query data from a completely different sheet tab?
Yes. You can reference another tab by wrapping its name in single quotes followed by an exclamation mark, like this: `=QUERY('Sheet2'!A1:E100, "SELECT A, B", 1)`.
