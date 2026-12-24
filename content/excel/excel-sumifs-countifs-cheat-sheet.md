---
title: "SUMIFS and COUNTIFS Cheat Sheet: Multiple Criteria, Dates & Wildcards"
slug: "excel-sumifs-countifs-cheat-sheet"
category: "excel"
description: "Quick reference for Excel SUMIFS and COUNTIFS with date range filters, exclusion operators (<>), partial text wildcards, and OR logic workarounds."
date: "2026-12-24"
reading_time: "6 min read"
keywords:
  - excel sumifs cheat sheet
  - countifs date range
  - sumifs not equal to
  - sumifs wildcard cell reference
pin_highlights:
  - "SUMIFS puts sum_range FIRST (opposite of older SUMIF)"
  - "Operators + cell refs need &: \">=\" & F2"
  - "Exclude values with \"<>Canceled\" or exclude blanks with \"<>\""
  - "Filter date ranges with >= StartDate and <= EndDate pairs"
  - "Use SUM(SUMIFS(... {\"A\",\"B\"})) for OR criteria on one column"
---

`SUMIFS` and `COUNTIFS` are the fastest way to build KPI dashboards and summary tables in Excel without PivotTables. Once you learn the quotation rules for comparison operators, dates, and wildcards, you can slice massive tables cleanly in a single line.

## Syntax & Argument Order Reference

```excel
=SUMIFS(sum_range, criteria_range1, criteria1, [criteria_range2, criteria2], ...)
=COUNTIFS(criteria_range1, criteria1, [criteria_range2, criteria2], ...)
```

> **Watch Out:** In legacy `SUMIF` (singular), `sum_range` comes **last**. In `SUMIFS` (plural), `sum_range` always comes **first**. Standardize on `SUMIFS` even for a single condition so you never mix up argument order.

## Criteria Operators Cheat Sheet Table

| Goal | Hard-Coded Criteria | Dynamic Cell Reference (`F2`) |
| --- | --- | --- |
| Equals exact text/number | `"West"` or `100` | `F2` |
| Not equal to | `"<>Canceled"` | `"<>" & F2` |
| Greater than or equal | `">=500"` | `">=" & F2` |
| Less than | `"<1000"` | `"<" & F2` |
| Blank cells only | `""` | `""` |
| Non-blank cells only | `"<>"` | `"<>"` |
| Contains substring | `"*Laptop*"` | `"*" & F2 & "*"` |
| Starts with text | `"INV-*"` | `F2 & "*"` |
| Exactly 5 characters | `"?????"` | `REPT("?", 5)` |

## Step-by-Step: 4 Real-World SUMIFS & COUNTIFS Formulas

1. **Sum Sales Between Two Dates**: Point two criteria pairs at the same Date column (`$A$2:$A$1000`) using start date in `F2` and end date in `G2`.

```excel
=SUMIFS($D$2:$D$1000, $A$2:$A$1000, ">=" & F2, $A$2:$A$1000, "<=" & G2)
```

2. **Count Active Deals Above $10,000 (Excluding Closed-Lost)**: Combine numeric threshold and `<>` exclusion in one `COUNTIFS`.

```excel
=COUNTIFS($C$2:$C$1000, ">10000", $B$2:$B$1000, "<>Closed-Lost")
```

3. **Sum Partial Product Matches Across a Region**: Wrap a cell reference with `"*" &` and `& "*"` to match any SKU description containing `"Pro"`.

```excel
=SUMIFS($D$2:$D$1000, $B$2:$B$1000, "*" & F2 & "*", $C$2:$C$1000, "North")
```

4. **Handle OR Logic on the Same Column**: By default, `SUMIFS` combines criteria with **AND**. To sum rows where Status is `"Paid"` **OR** `"Pending"`, pass an array constant inside `SUM(...)`:

```excel
=SUM(SUMIFS($D$2:$D$1000, $B$2:$B$1000, {"Paid","Pending"}))
```

## Common Pitfalls & Fast Fixes

| Symptom | Why It Happens | Solution |
| --- | --- | --- |
| `#VALUE!` error | One criteria range has a different row count than `sum_range` | Lock every range to the exact same start/end rows (e.g., `$2:$1000`). |
| Returns `0` on date filter | Dates in column A are stored as text strings | Select the date column &rarr; Data &rarr; Text to Columns &rarr; Finish, or use `DATE(2026,1,1)`. |
| `">F2"` returns `0` | Excel checks for literal text `"F2"` instead of cell value | Move cell reference outside quotes: `">" & F2`. |
| Numbers > 15 digits collide | `SUMIFS`/`COUNTIFS` coerces numeric strings to 15-digit floats | Use `SUMPRODUCT((Range=Key)*SumRange)` for 16+ digit IDs or credit card numbers. |

## Frequently Asked Questions

### Can SUMIFS use criteria from a closed workbook?
No. `SUMIFS` and `COUNTIFS` return `#VALUE!` if they reference ranges in a closed external workbook. Use `SUMPRODUCT` instead when you must summarize closed external files.

### How do I count non-blank cells that are not empty formula strings (`""`)?
`"<>"` counts cells containing a formula that outputs `""` as non-blank! To exclude formula blanks in text columns, use `"?*"` (at least one text character): `=COUNTIFS($A$2:$A$500, "?*")`.

### Are SUMIFS and COUNTIFS case-sensitive?
No. Both treat `"east"` and `"EAST"` as identical. For case-sensitive conditional sums, use `=SUMPRODUCT(--EXACT($A$2:$A$500, F2), $D$2:$D$500)`.

### How do I match a literal asterisk `*` or question mark `?`?
Prefix the wildcard character with a tilde `~`. For example, `"*~**"` matches any cell containing an actual `*` character.
