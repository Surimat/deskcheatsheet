---
title: "Excel FILTER, SORT & UNIQUE Cheat Sheet: Dynamic Array Formulas"
slug: "excel-filter-sort-unique-dynamic-arrays"
category: "excel"
description: "Master Excel FILTER, SORT, UNIQUE, and SORTBY dynamic array formulas. Copy-ready examples for multiple criteria, if_empty handling, and spill error fixes."
date: "2026-12-25"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "excel filter sort unique formula multiple criteria"
  - "excel dynamic array formulas cheat sheet"
  - "excel filter function multiple criteria"
  - "excel sortby and unique formulas"
  - "excel spill error troubleshooting"
pin_highlights:
  - "Use * for AND criteria and + for OR inside FILTER formulas."
  - "Wrap FILTER inside UNIQUE and SORT for clean dynamic dropdown lists."
  - "Always set the if_empty argument to prevent #CALC! errors in reports."
---

Excel's dynamic array functions replace clunky PivotTables and helper columns with self-expanding spill formulas that recalculate the instant source data changes. This cheat sheet covers exact syntax, multiple-criteria boolean logic, nested pipelines, and error fixes for `FILTER`, `SORT`, `UNIQUE`, and `SORTBY` in Microsoft 365 and Excel 2021+.

## Dynamic Array Quick-Reference Table

All examples below reference a table named `SalesData` (or range `A2:E100`) with columns: `Date` (A), `Region` (B), `Rep` (C), `Category` (D), and `Revenue` (E).

| Function | Exact Syntax | Copy-Ready Example | What It Returns |
| --- | --- | --- | --- |
| `FILTER` | `=FILTER(array, include, [if_empty])` | `=FILTER(A2:E100, B2:B100="West", "No rows")` | Matching rows, or fallback text if empty |
| `SORT` | `=SORT(array, [sort_index], [sort_order], [by_col])` | `=SORT(A2:E100, 5, -1)` | All rows sorted by column 5 descending (`1` asc, `-1` desc) |
| `SORT` (multi-level) | `=SORT(array, {idx1,idx2}, {ord1,ord2})` | `=SORT(A2:E100, {2,5}, {1,-1})` | Sorted by Region asc, then Revenue desc |
| `SORTBY` | `=SORTBY(array, by_array1, [ord1], ...)` | `=SORTBY(A2:C100, E2:E100, -1)` | Columns A:C sorted by external column E descending |
| `UNIQUE` | `=UNIQUE(array, [by_col], [exactly_once])` | `=UNIQUE(B2:B100)` | Distinct list of values in first-seen order |
| `UNIQUE` (singles) | `=UNIQUE(array, FALSE, TRUE)` | `=UNIQUE(C2:C100, FALSE, TRUE)` | Values appearing exactly one time |
| Combined pipeline | `=SORT(UNIQUE(FILTER(...)))` | `=SORT(UNIQUE(FILTER(C2:C100, B2:B100="West", "None")))` | Alphabetical unique reps in the West region |

## Multiple-Criteria Logic Operators

Never put standard `AND()` or `OR()` functions inside `=FILTER(` because they collapse arrays into a single `TRUE` or `FALSE` value. Use arithmetic operators instead to evaluate row-by-row boolean arrays (`TRUE = 1`, `FALSE = 0`; any non-zero sum counts as `TRUE`).

| Logic Type | Operator Pattern | Example `include` Expression |
| --- | --- | --- |
| AND (both required) | `(cond1)*(cond2)` | `(B2:B100="West")*(E2:E100>=5000)` |
| OR (either allowed) | `(cond1)+(cond2)` | `(B2:B100="West")+(B2:B100="East")` |
| Combined AND + OR | `((cond1)+(cond2))*(cond3)` | `((B2:B100="West")+(B2:B100="East"))*(D2:D100<>"Clearance")` |
| Exclude / NOT | `range<>"text"` or `(cond)=0` | `(D2:D100<>"Internal")*(E2:E100>0)` |
| Partial text match | `ISNUMBER(SEARCH("str", range))` | `ISNUMBER(SEARCH("pro", D2:D100))` |
| Match against a list | `(COUNTIF(list, range)>0)*(range<>"")` | `(COUNTIF(G2:G5, B2:B100)>0)*(B2:B100<>"")` |
| Ignore blank cells | `range<>""` | `(C2:C100<>"")*(E2:E100>0)` |

Always wrap each condition in parentheses before multiplying or adding to preserve operator precedence. If a numeric column may contain stray text (which evaluates greater than any number in Excel), add `*ISNUMBER(E2:E100)` to guard comparisons.

## Step-by-Step: Build a Filtered, Sorted, Unique Report

### 1. Filter with Multiple Criteria and an `if_empty` Fallback

Convert your raw dataset to an Excel Table (`Ctrl + T`, named `SalesData`) so new rows automatically enter your formulas while headers and totals rows stay excluded. Write the dynamic array formula in a blank cell outside the table, using `*` for AND, `+` for OR, and the `if_empty` third argument to prevent `#CALC!` errors.

```excel
=FILTER(SalesData, ((SalesData[Region]="West")+(SalesData[Region]="East"))*(SalesData[Revenue]>=5000), "No matching rows")
```

To add a case-insensitive keyword filter and exclude blanks, multiply another condition onto the `include` argument (`SEARCH` errors on blanks, and `ISNUMBER` turns those safely into `FALSE`):

```excel
=FILTER(SalesData, ISNUMBER(SEARCH("pro", SalesData[Category]))*(SalesData[Rep]<>"")*(SalesData[Revenue]>=1000), "No matching rows")
```

### 2. Sort Filtered Results by One or Multiple Columns

Wrap `=FILTER(` inside `=SORT(` and pass a column index array plus a matching sort-order array (`1` for ascending, `-1` for descending). Putting `if_empty` directly inside `=SORT(` triggers `#VALUE!` whenever the sort index exceeds 1 on a 1x1 fallback text message, so guard with `LET` (checking `COLUMNS(f)=1` works for any multi-column range):

```excel
=LET(f, FILTER(A2:E100, (B2:B100="West")*(E2:E100>=5000), "No matching rows"), IF(COLUMNS(f)=1, f, SORT(f, {2,5}, {1,-1})))
```

For a faster one-liner, omit `if_empty` and wrap `IFERROR` outside `=SORT(`—just note that `IFERROR` will also replace any pre-existing error cell inside matching rows with the fallback text:

```excel
=IFERROR(SORT(FILTER(A2:E100, (B2:B100="West")*(E2:E100>=5000)), 5, -1), "No matching rows")
```

### 3. Sort by Columns Excluded from Output with `SORTBY`

Use `=SORTBY(` whenever you need to sort by columns you exclude from the output, or by an external calculation such as total revenue per rep.

```excel
=SORTBY(A2:C100, B2:B100, 1, E2:E100, -1)
```

To rank unique sales reps by their total revenue in descending order while excluding blank cells and handling an empty column safely:

```excel
=LET(u, UNIQUE(FILTER(SalesData[Rep], SalesData[Rep]<>"", "No reps")), SORTBY(u, SUMIFS(SalesData[Revenue], SalesData[Rep], u), -1))
```

### 4. Extract Sorted Unique Lists for Dropdowns

Nest `=FILTER(` inside `=UNIQUE(` and `=SORT(` to generate clean, alphabetized distinct lists. Because a single-column array always sorts by column 1, `if_empty` works safely inside the inner `=FILTER(` without causing `#VALUE!`.

```excel
=SORT(UNIQUE(FILTER(SalesData[Rep], (SalesData[Region]="West")*(SalesData[Rep]<>""), "No reps")))
```

To audit anomalies by listing reps who closed only one order in the dataset, filter out blanks first (so a single blank cell does not appear as `0`), set `UNIQUE`'s third argument (`exactly_once`) to `TRUE`, and wrap with `IFERROR` in case zero single-order reps exist:

```excel
=IFERROR(SORT(UNIQUE(FILTER(SalesData[Rep], SalesData[Rep]<>""), FALSE, TRUE)), "No single-order reps")
```

### 5. Return Non-Adjacent Columns Safely

In Microsoft 365, Excel 2024+, and Excel for the Web, wrap `CHOOSECOLS` around your source range *before* filtering rows so `if_empty` catches empty results cleanly (and you can reorder columns arbitrarily):

```excel
=FILTER(CHOOSECOLS(A2:E100, 1, 3, 5), B2:B100="West", "No matching rows")
```

In Excel 2021 (where `CHOOSECOLS` returns `#NAME?`), apply a horizontal `=FILTER(` mask inside the row filter—this keeps columns in their original left-to-right order:

```excel
=FILTER(FILTER(A2:E100, {1,0,1,0,1}), B2:B100="West", "No matching rows")
```

> **Pro Tip:** Excel does not accept dynamic array formulas directly inside the Data Validation Source box. Place your `=SORT(UNIQUE(FILTER(...)))` formula on a dedicated `Lists` tab starting at cell `A2`, then point Data Validation (List source) to `=Lists!$A$2#`. The `#` spill operator links directly to the entire dynamic array so your dropdown updates automatically with zero named-range or `OFFSET` volatility.

## Common Mistakes & Troubleshooting

| Error / Symptom | Root Cause | Fix / Working Formula |
| --- | --- | --- |
| `#SPILL!` | Occupied cells, merged cells, or formula entered inside an Excel Table | Clear all cells below/right of the formula; move dynamic formulas out of structured Tables |
| `#CALC!` | `=FILTER(` matched zero rows without `if_empty`, or `UNIQUE(..., FALSE, TRUE)` found zero single-occurrence items | Add `if_empty`: `=FILTER(A2:E100, B2:B100="West", "No matches")`, or wrap `IFERROR` around `UNIQUE` singles |
| `#VALUE!` | Mismatched row heights, or `=SORT(` using index `>1` on a 1x1 `if_empty` text result | Align all ranges (`A2:E100` with `B2:B100`); use `LET` or `IFERROR` around `=SORT(` |
| Wrong / empty results | Used `AND()` or `OR()` instead of arithmetic operators | Replace `AND(a,b)` with `(a)*(b)` and `OR(a,b)` with `(a)+(b)` |
| `#NAME?` | Excel 2019 or earlier, or `CHOOSECOLS` used in Excel 2021 | Use Microsoft 365 / Excel 2021+, or swap `CHOOSECOLS` for a horizontal `=FILTER(` mask |
| Stray `0` row in output | Source range includes blank cells that Excel coerces to zero | Convert data to an Excel Table or filter out blanks with `*(range<>"")` |
| `#REF!` on `#` reference | Referenced spill anchor cell was deleted or source workbook is closed | Restore the anchor formula or keep the source workbook open |

## Frequently Asked Questions

### Why does my Excel FILTER formula return #CALC! when nothing matches?

Excel cannot spill an empty array onto a worksheet, so `=FILTER(` returns `#CALC!` whenever zero rows satisfy the `include` criteria (the same applies when `=UNIQUE(..., FALSE, TRUE)` finds no values appearing exactly once). Supply the optional third `if_empty` argument—such as `"No matches"` or `""`—to return a clean fallback value instead.

### Can I use SORT and FILTER together with multiple criteria and still show a fallback message?

Yes, but avoid putting `if_empty` directly inside `=FILTER(` when `=SORT(` requests a column index greater than 1, because sorting a 1x1 fallback text cell by column 5 returns `#VALUE!`. Use `=LET(f, FILTER(A2:E100, cond, "No matches"), IF(COLUMNS(f)=1, f, SORT(f, 5, -1)))` to avoid masking unrelated cell errors, or use `=IFERROR(SORT(FILTER(A2:E100, cond), 5, -1), "No matches")` when your source data is error-free.

### What is the difference between SORT and SORTBY in Excel?

`=SORT(` orders an array using numeric column positions inside the output itself (such as column `5` for Revenue). `=SORTBY(` orders an array using one or more external range or calculated arrays of matching height, letting you sort by hidden columns you exclude from the output or by dynamic aggregations like `SUMIFS`.

### How do I make a dynamic dropdown list using UNIQUE, SORT, and FILTER?

Enter `=SORT(UNIQUE(FILTER(SalesData[Rep], (SalesData[Region]="West")*(SalesData[Rep]<>""), "No reps")))` in a clean helper cell such as `Lists!A2`. Open **Data > Data Validation**, choose **List**, and set the Source to `=Lists!$A$2#` (Excel 365 and Excel 2021+) so the dropdown expands and shrinks automatically whenever records change.
