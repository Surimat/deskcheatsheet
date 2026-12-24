---
title: "Excel IF, IFS, AND, OR Cheat Sheet: Clean Conditional Formulas"
slug: "excel-if-ifs-nested-logic"
category: "excel"
description: "Write clean, readable Excel conditional formulas using IF, IFS, SWITCH, AND, and OR — with blank-cell handling, tiered logic tables, and debugging tips."
date: "2026-12-24"
reading_time: "5 min read"
keywords:
  - excel if ifs cheat sheet
  - excel if and or formula
  - replace nested if excel
  - excel if blank cell
pin_highlights:
  - "Basic IF: =IF(test, value_if_true, value_if_false)"
  - "Combine rules with AND() and OR() inside the test"
  - "Use IFS() instead of 4+ deeply nested IF() parentheses"
  - "Always end IFS() with TRUE, \"Default\" as a catch-all"
  - "Use SWITCH() when matching one cell against exact labels"
---

Nested `IF` statements turn unreadable fast once you pass three branches. Modern Excel gives you `IFS`, `SWITCH`, `AND`, and `OR` so your business rules stay clean, auditable, and easy for coworkers to edit.

## Choosing the Right Conditional Function

| Function | Best Used For | Compatibility |
| --- | --- | --- |
| `IF` | Simple binary Pass/Fail or Yes/No checks | All Excel versions |
| `IF` + `AND` / `OR` | Multi-condition checks that produce 2 outcomes | All Excel versions |
| `IFS` | Tiered thresholds (grades, discounts, SLA buckets) | Excel 2019+, Microsoft 365 |
| `SWITCH` | Exact 1-to-1 code mapping (e.g., `"US"` &rarr; `"North America"`) | Excel 2019+, Microsoft 365 |
| `XLOOKUP(..., -1)` | 5+ numeric tiers stored in a maintainable lookup table | Excel 2021+, Microsoft 365 |

## Step-by-Step: 5 Clean Conditional Formula Patterns

1. **Standard IF Check (Status Flag)**: Mark any order over `$500` as `"Priority"`, otherwise `"Standard"`.

```excel
=IF(B2>500, "Priority", "Standard")
```

2. **IF with AND (All Conditions Must Pass)**: Award a bonus only when Sales (`B2`) are at least `10000` **and** CSAT (`C2`) is at least `4.5`.

```excel
=IF(AND(B2>=10000, C2>=4.5), "Bonus", "No Bonus")
```

3. **IF with OR (Any Condition Passes)**: Flag an invoice for review if it is overdue **or** exceeds `$25,000`.

```excel
=IF(OR(C2="Overdue", B2>25000), "Review", "OK")
```

4. **Replace Nested IFs with IFS (Always Put Highest Threshold First)**: Order checks from strictest to broadest, and finish with `TRUE` as the default fallback so `IFS` never throws `#N/A`.

```excel
=IFS(
  B2>=90, "A",
  B2>=80, "B",
  B2>=70, "C",
  B2>=60, "D",
  TRUE,   "F"
)
```

5. **Map Exact Codes with SWITCH**: Evaluate `A2` once instead of repeating `A2="..."` five times.

```excel
=SWITCH(A2, "P1", "Critical", "P2", "High", "P3", "Normal", "Low")
```

## Handling Blank Cells Safely

| Check | Formula | Behavior |
| --- | --- | --- |
| True empty cell only | `=IF(ISBLANK(A2), "", B2*0.1)` | Returns empty string if `A2` has nothing at all. |
| Empty OR formula returning `""` | `=IF(A2="", "", B2*0.1)` | Catches both truly blank cells and empty formula strings (recommended). |
| Non-empty check | `=IF(A2<>"", "Filled", "Missing")` | Ideal for progress trackers and required form fields. |

> **Pro Tip:** Never wrap numbers in quotes (`"100"`) inside an `IF` result if downstream formulas need to `SUM` or `AVERAGE` that column. Write `100`, not `"100"`.

## Frequently Asked Questions

### Why does my IFS formula return #N/A?
`IFS` throws `#N/A` whenever none of the logical conditions evaluate to `TRUE`. Always append a final catch-all pair `TRUE, "Other"` (or `TRUE, 0`) at the very end of every `IFS` formula.

### Why does Excel treat a blank cell as greater than a number or equal to zero?
In Excel, a blank cell evaluates to `0` in numeric comparisons, while text strings (including `""`) are always considered **greater than any number**. Check `IF(A2="", "", ...)` first before running `A2>100`.

### Can I combine AND and OR inside the same IF?
Yes. Nest `OR` inside `AND` (or vice versa): `=IF(AND(A2="Active", OR(B2="US", B2="CA")), "Eligible", "Ineligible")`.

### When should I stop using IFS and switch to a lookup table?
Once you have more than 4–5 numeric brackets (such as tax bands or shipping weights), put the thresholds in a small two-column table and use `XLOOKUP(..., -1)` or `INDEX/MATCH` so rate updates require editing cells instead of rewriting formulas.
