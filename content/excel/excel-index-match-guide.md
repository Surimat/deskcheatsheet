---
title: "INDEX MATCH Cheat Sheet: Left Lookups, Two-Way & Multi-Criteria Formulas"
slug: "excel-index-match-guide"
category: "excel"
description: "Complete Excel INDEX MATCH cheat sheet with left lookups, 2D row-and-column matrix lookups, multi-criteria matching, and full compatibility across all Excel versions."
date: "2026-12-24"
reading_time: "6 min read"
keywords:
  - excel index match cheat sheet
  - two way lookup index match
  - index match multiple criteria
  - index match vs xlookup
pin_highlights:
  - "Basic: =INDEX(return_col, MATCH(lookup, lookup_col, 0))"
  - "Works in EVERY Excel version — including Excel 2013/2016/2019"
  - "Two-way matrix: =INDEX(grid, MATCH(row, rows, 0), MATCH(col, cols, 0))"
  - "Multi-criteria without helper columns using 1 / ((A=x)*(B=y))"
  - "Wrap in IFERROR(..., \"Not Found\") for clean reports"
---

`INDEX` and `MATCH` remain the gold-standard lookup pair whenever you need universal compatibility across every Excel version (including Excel 2016, 2019, Google Sheets, and LibreOffice) or fast two-dimensional row-and-column matrix lookups.

## How INDEX and MATCH Work Together

| Function | Syntax | Job in the Formula |
| --- | --- | --- |
| `MATCH` | `MATCH(lookup_value, lookup_array, 0)` | Finds the **position number** (row or column index) of your target value. Always pass `0` for exact match. |
| `INDEX` | `INDEX(return_array, row_num, [col_num])` | Fetches the **actual cell value** sitting at that row (and optional column) inside the return range. |

Think of `MATCH` as finding the apartment number on a building directory, and `INDEX` as walking straight to that door to fetch the package.

## Copy-Ready INDEX MATCH Pattern Table

| Use Case | Copy-Paste Formula |
| --- | --- |
| Exact vertical lookup (left or right) | `=INDEX($A$2:$A$500, MATCH(E2, $C$2:$C$500, 0))` |
| Exact lookup with clean fallback | `=IFERROR(INDEX($D$2:$D$500, MATCH(E2, $A$2:$A$500, 0)), "Missing")` |
| Two-way lookup (Row + Column header) | `=INDEX($B$2:$M$50, MATCH(P2, $A$2:$A$50, 0), MATCH(Q2, $B$1:$M$1, 0))` |
| Multi-criteria exact lookup | `=INDEX($D$2:$D$500, MATCH(1, ($A$2:$A$500=F2)*($B$2:$B$500=G2), 0))` |
| Case-sensitive lookup | `=INDEX($B$2:$B$500, MATCH(TRUE, EXACT(F2, $A$2:$A$500), 0))` |

## Step-by-Step: Build a Two-Way Matrix Lookup

Suppose `A2:A20` lists Product Names, `B1:M1` lists Months (`Jan` through `Dec`), and `B2:M20` holds monthly revenue. You want to pull the exact revenue for the Product in `P2` and Month in `Q2`.

1. **Select the data grid only (no headers)** as the first argument of `INDEX`: `$B$2:$M$20`.
2. **Find the matching row number** using the first `MATCH`: `MATCH(P2, $A$2:$A$20, 0)`.
3. **Find the matching column number** using the second `MATCH`: `MATCH(Q2, $B$1:$M$1, 0)`.
4. **Combine them and wrap in `IFERROR`** so missing headers display a readable label:

```excel
=IFERROR(
  INDEX($B$2:$M$20, MATCH(P2, $A$2:$A$20, 0), MATCH(Q2, $B$1:$M$1, 0)),
  "Not Found"
)
```

5. **Verify alignment**: Confirm that `$A$2:$A$20` has the exact same number of rows as `$B$2:$M$20`, and `$B$1:$M$1` has the exact same number of columns.

## Step-by-Step: Multi-Criteria INDEX MATCH Without Helper Columns

When a single ID is not unique — for example, finding a salary by both **Department** (`F2`) and **Job Title** (`G2`) — multiply Boolean tests inside `MATCH(1, ..., 0)`:

1. Build each condition inside parentheses: `($A$2:$A$500=F2)` and `($B$2:$B$500=G2)`.
2. Multiply them together: `TRUE * TRUE` becomes `1`; any mismatch becomes `0`.
3. Ask `MATCH` to find the first `1` with exact match `0`:

```excel
=IFERROR(
  INDEX($D$2:$D$500, MATCH(1, ($A$2:$A$500=F2)*($B$2:$B$500=G2), 0)),
  "No Match"
)
```

> **Legacy Excel Note:** In Microsoft 365 and Excel 2021+, press **Enter** normally. In Excel 2019 or earlier, confirm multi-criteria `INDEX MATCH` with **Ctrl + Shift + Enter** so Excel wraps it as an array formula `{...}`.

## Frequently Asked Questions

### Why does my INDEX MATCH return the wrong row?
Nine times out of ten, the starting row of your `INDEX` range and `MATCH` range do not align (for example, `INDEX(A1:A100, ...)` paired with `MATCH(E2, B2:B100, 0)` shifts every answer up by one row). Always match starting and ending row numbers.

### When should I still choose INDEX MATCH over XLOOKUP?
Choose `INDEX MATCH` when workbooks must open cleanly in Excel 2016/2019, when doing a single-formula 2D row-and-column intersection lookup, or when referencing closed external workbooks (unlike `XLOOKUP`, basic `INDEX MATCH` evaluates against closed workbooks).

### Why do I get #REF! with INDEX MATCH?
`#REF!` appears when `MATCH` returns a row or column index larger than the dimensions of the `INDEX` array. Double-check that you didn't reference an entire column `A:A` in `MATCH` while restricting `INDEX` to `B2:B50`.

### Can INDEX MATCH use wildcards like * and ?
Yes. With `match_type` set to `0`, `MATCH` automatically supports `*` (any characters) and `?` (single character): `=INDEX($B$2:$B$200, MATCH("*"&F2&"*", $A$2:$A$200, 0))`.
