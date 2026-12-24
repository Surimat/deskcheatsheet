---
title: "XLOOKUP in Excel: Complete Formula Cheat Sheet & Examples"
slug: "excel-xlookup-cheat-sheet"
category: "excel"
description: "Master Excel XLOOKUP with copy-ready syntax tables, left lookups, multi-criteria formulas, wildcard matching, and instant #N/A fixes."
date: "2026-12-24"
reading_time: "6 min read"
keywords:
  - excel xlookup cheat sheet
  - xlookup multiple criteria
  - xlookup vs vlookup
  - fix xlookup #N/A
pin_highlights:
  - "Syntax: =XLOOKUP(lookup, lookup_array, return_array, [if_not_found])"
  - "Defaults to exact match — no more FALSE at the end"
  - "Look left, right, or return multiple columns at once"
  - "Combine criteria with &: =XLOOKUP(A2&B2, Range1&Range2, Return)"
  - "Use match_mode 2 for * and ? wildcard lookups"
---

`XLOOKUP` replaces `VLOOKUP`, `HLOOKUP`, and most `INDEX/MATCH` formulas in Microsoft 365 and Excel 2021+. It defaults to an exact match, looks left or right freely, handles missing values natively without wrapping in `IFERROR`, and spills multiple return columns in a single formula.

## XLOOKUP Syntax & Arguments Table

```excel
=XLOOKUP(lookup_value, lookup_array, return_array, [if_not_found], [match_mode], [search_mode])
```

| Argument | Required? | Default | What It Controls |
| --- | --- | --- | --- |
| `lookup_value` | Yes | — | The ID, SKU, email, or cell you are searching for (e.g., `E2`). |
| `lookup_array` | Yes | — | The single row or column where Excel searches (e.g., `A2:A500`). |
| `return_array` | Yes | — | The column(s) or row(s) to return when a match is found (e.g., `C2:C500`). |
| `[if_not_found]` | No | `#N/A` | Custom fallback text or value such as `"Not Found"` or `0`. |
| `[match_mode]` | No | `0` (Exact) | `0` Exact, `-1` Exact or next smaller, `1` Exact or next larger, `2` Wildcard (`*`, `?`). |
| `[search_mode]` | No | `1` (Top down) | `1` First-to-last, `-1` Last-to-first (latest record), `2` / `-2` Binary search on sorted data. |

## XLOOKUP vs. VLOOKUP Quick Comparison

| Capability | XLOOKUP | VLOOKUP |
| --- | --- | --- |
| Default match mode | Exact match (`0`) | Approximate match (`TRUE` — common bug source) |
| Lookup column to the left | Supported natively | Not supported without helper column |
| Insert/delete columns safely | Yes (separate arrays) | Breaks hard-coded column index numbers |
| Built-in `#N/A` fallback | Yes (`[if_not_found]`) | Requires wrapping in `IFERROR` |
| Return last matching entry | Yes (`search_mode = -1`) | Not supported natively |

## Step-by-Step: 5 Everyday XLOOKUP Formulas

Follow these steps to apply the five highest-value `XLOOKUP` patterns in real workbooks:

1. **Basic Exact Lookup with Fallback**: Replace `#N/A` errors automatically when looking up product SKU `F2` in `A2:A200` and returning price from `D2:D200`.

```excel
=XLOOKUP(F2, $A$2:$A$200, $D$2:$D$200, "SKU Missing")
```

2. **Return Multiple Columns at Once (Spill Range)**: Point `return_array` at a multi-column block (`B2:D200`) and leave cells to the right blank so Excel spills Name, Department, and Salary together.

```excel
=XLOOKUP(F2, $A$2:$A$200, $B$2:$D$200, "Not Found")
```

3. **Find the Latest Entry (Bottom-to-Top Search)**: Set `search_mode` to `-1` to pull the most recent invoice or price update for customer `F2`.

```excel
=XLOOKUP(F2, $A$2:$A$500, $C$2:$C$500, 0, 0, -1)
```

4. **Multi-Criteria Lookup (Match Two Columns)**: Concatenate both the lookup values and the lookup ranges with `&` (or use Boolean multiplication `1` with `(Range1=Val1)*(Range2=Val2)`).

```excel
=XLOOKUP(F2 & "|" & G2, $A$2:$A$500 & "|" & $B$2:$B$500, $D$2:$D$500, "No Match")
```

5. **Partial Text / Wildcard Lookup**: Pass `2` for `match_mode` when searching for a substring inside product descriptions.

```excel
=XLOOKUP("*" & F2 & "*", $B$2:$B$500, $D$2:$D$500, "No Match", 2)
```

> **Pro Tip:** Always add a separator like `"|"` when concatenating multi-criteria keys (`A2&"|"&B2`). Without a delimiter, `"12" & "3"` collides with `"1" & "23"`.

## Fixing Common XLOOKUP Errors

| Error | Root Cause | Fast Fix |
| --- | --- | --- |
| `#N/A` | Trailing spaces or number stored as text | Wrap lookup keys with `TRIM()` or coerce text numbers with `--E2` or `VALUE()`. |
| `#VALUE!` | `lookup_array` and `return_array` have different row counts | Make sure both ranges start and end on the exact same row (e.g., `2:500`). |
| `#SPILL!` | Multi-column return is blocked by non-empty cells | Clear cells to the right of the formula or narrow `return_array` to one column. |
| `#NAME?` | Older Excel version (Excel 2019 or earlier) | Switch to `INDEX/MATCH`, which works in every version of Excel. |

## Frequently Asked Questions

### Does XLOOKUP work in Excel 2019 or Excel 2016?
No. `XLOOKUP` requires Microsoft 365, Excel 2021, Excel 2024, or Excel for the Web. If you share files with teammates on Excel 2016/2019, use `INDEX` and `MATCH` instead so formulas do not evaluate to `#NAME?`.

### Is XLOOKUP case-sensitive?
No, `XLOOKUP` ignores letter casing by default (`"abc"` matches `"ABC"`). For a case-sensitive lookup, pair `XLOOKUP` with `EXACT`: `=XLOOKUP(TRUE, EXACT(F2, $A$2:$A$200), $B$2:$B$200, "Not Found")`.

### Can XLOOKUP look up values in a closed workbook?
No. If the external source workbook is closed, `XLOOKUP` returns `#VALUE!` upon recalculation. Open both workbooks or import the external table with Power Query.

### How do I perform a tiered commission or tax bracket lookup?
Set `match_mode` to `-1` (exact match or next smaller item). For example, `=XLOOKUP(B2, $E$2:$E$6, $F$2:$F$6, 0, -1)` matches a sales figure to its lower bracket threshold cleanly.
