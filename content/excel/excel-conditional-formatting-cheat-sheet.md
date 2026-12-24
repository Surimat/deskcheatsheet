---
title: "Excel Conditional Formatting Cheat Sheet: Custom Formulas & Rules"
slug: "excel-conditional-formatting-cheat-sheet"
category: "excel"
description: "Master Excel conditional formatting with copy-ready custom formulas to highlight entire rows, spot duplicates, flag due dates, and fix rule conflicts."
date: "2026-12-24"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "Excel conditional formatting"
  - "conditional formatting custom formulas"
  - "highlight entire row Excel"
  - "Excel duplicate values formula"
  - "conditional formatting date rules"
  - "Excel Manage Rules precedence"
pin_highlights:
  - "Lock the column with $ ($C2) to highlight entire rows dynamically."
  - "Spot duplicates, blanks, and deadlines due within 30 days instantly."
  - "Order rules in Manage Rules and use Stop If True to prevent conflicts."
---

Built-in Excel presets handle basic cell shading, but custom formula rules let you highlight entire rows, flag upcoming deadlines, and catch duplicate records automatically. Every formula below assumes headers sit in row 1 and your active selection starts at cell `A2` covering `A2:F100`.

## Quick-Reference Formula Cheat Sheet

Copy any formula directly into **New Rule > Use a formula to determine which cells to format**. Adjust the column letters to match your sheet, keeping row `2` equal to the first row of your selected range.

| Formatting Goal | Custom Formula (`Applies to: =$A$2:$F$100`) | Anchor Notes |
| --- | --- | --- |
| Highlight entire row by status | `=$C2="Overdue"` | Locks column `C`; case-insensitive |
| Match either of two statuses (`OR`) | `=OR($C2="Overdue",$C2="At Risk")` | Triggers if either condition is true |
| Open items past due (`AND`, blank-safe) | `=AND($C2="Open",$D2<>"",$D2<TODAY())` | Ignores blank due dates in column `D` |
| Due within next 30 days | `=AND($D2<>"",$D2>=TODAY(),$D2<=TODAY()+30)` | Includes today through day 30 |
| Current month and year dates | `=AND(ISNUMBER($D2),MONTH($D2)=MONTH(TODAY()),YEAR($D2)=YEAR(TODAY()))` | Skips text cells and prior years |
| Weekend dates (Sat/Sun) | `=AND(ISNUMBER($D2),WEEKDAY($D2,2)>5)` | Mode `2` sets Mon=1 through Sun=7 |
| Duplicate IDs (single key column) | `=AND($A2<>"",COUNTIF($A$2:$A$100,$A2)>1)` | Ignores blank rows |
| Duplicate combinations (2 columns) | `=AND($A2<>"",$B2<>"",COUNTIFS($A$2:$A$100,$A2,$B$2:$B$100,$B2)>1)` | Matches both column `A` and `B`, skips incomplete rows |
| Partial text match anywhere in cell | `=ISNUMBER(SEARCH("urgent",$E2))` | `SEARCH` is case-insensitive |
| Empty cells inside active rows | `=AND($A2<>"",A2="")` | Works on `A2:F100` without column shift; catches `""` too |
| Top 3 values (with ties) | `=AND(ISNUMBER($F2),$F2>=LARGE($F$2:$F$100,3))` | Locks `$F$2:$F$100`, skips text (needs 3+ numeric cells) |
| Flag column mismatches | `=$C2<>$D2` | Highlights row when columns differ |
| Highlight formula error cells only | `=ISERROR(A2)` | Relative ref checks each cell itself |
| Alternating row shading | `=MOD(ROW(),2)=0` | Simple zebra stripes on unfiltered lists |

## Dollar-Sign Anchoring Cheat Sheet

Excel evaluates your formula relative to the **active cell** (the top-left white cell of your selection). One misplaced `$` sign is the most common reason a rule shades only a single column or shifts rows unexpectedly.

| Reference | Locked Axis | Behavior Across `A2:F100` |
| --- | --- | --- |
| `$C2` | Column only | Tests column `C` for every cell in the same row (highlights full rows) |
| `C$2` | Row only | Tests row `2` header or threshold for every cell in the same column |
| `$C$2` | Both locked | Tests one fixed global cell (like a target threshold or search box) |
| `A2` | Fully relative | Tests each individual cell independently inside the selected range |

## Step-by-Step: Build Dynamic Conditional Formatting Rules

Follow this workflow to apply row-level alerts, duplicate checks, and deadline trackers without breaking cell references.

1. **Select your data range without headers.** Click cell `A2` and drag (or press `Ctrl + Shift + Arrow`) to select `A2:F100`. Verify that the Name Box shows `A2`—your formula must reference that exact starting row.

2. **Open the New Formatting Rule dialog.** Go to **Home > Conditional Formatting > New Rule** (Windows KeyTip sequence: press `Alt`, then `H`, `L`, `N`), then select **Use a formula to determine which cells to format**.

3. **Paste a row-highlighting or deadline rule.** For example, to highlight any row in `A2:F100` whose task is open and due within the next 14 days (Status in column `C`, Due Date in column `D`), enter:

```excel
=AND($C2="Open",$D2<>"",$D2>=TODAY(),$D2<=TODAY()+14)
```

4. **Prevent duplicate entries across two key fields.** If an invoice can only appear once per vendor (Vendor in column `A`, Invoice # in column `B`), add a second rule with:

```excel
=AND($A2<>"",$B2<>"",COUNTIFS($A$2:$A$100,$A2,$B$2:$B$100,$B2)>1)
```

5. **Highlight cells that contain a keyword or dynamic search box.** Point your rule at an input cell (say `$H$1`) so teammates can filter visually without editing formulas:

```excel
=AND($H$1<>"",ISNUMBER(SEARCH($H$1,$E2)))
```

6. **Set readable formatting and manage rule order.** Click **Format**, pick a soft Fill color (light red, amber, or green) with dark contrasting font, and click **OK**. Open **Home > Conditional Formatting > Manage Rules** (KeyTip sequence: `Alt`, `H`, `L`, `R`), switch the dropdown to **This Worksheet**, and drag your highest-priority rule (such as *Overdue*) to the top. Check **Stop If True** whenever a higher rule should block lower rules from overriding it.

7. **Switch zebra striping for filtered tables (optional).** Standard `MOD(ROW(),2)=0` breaks when filters or manual hiding conceal rows. Use `SUBTOTAL(103, ...)` with a non-blank check instead so alternating stripes recalculate across visible active rows only (assuming column `A` has no blank active rows):

```excel
=AND($A2<>"",MOD(SUBTOTAL(103,$A$2:$A2),2)=0)
```

> **Pro Tip:** Before pasting a complex formula into **New Rule**, test it inside an empty helper column on row 2 and fill down. When every target row displays `TRUE` and every other row displays `FALSE`, paste the formula into Conditional Formatting and delete the helper column. Convert your dataset into an Excel Table (`Ctrl + T`) so rules auto-expand for new rows, and always use **Paste Special > Values** (`Ctrl + Alt + V`, then `V`) when copying data in to stop `Applies to` ranges from fragmenting.

## Common Conditional Formatting Fixes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Wrong rows highlighted (shifted up/down by 1) | Formula row doesn't match top row of `Applies to` | Open **Manage Rules** and align formula row (e.g., `$C2`) with start row (`$A$2:$F$100`) |
| Blank cells shaded as overdue | Excel evaluates blank cells as `0`, which is `<TODAY()` | Add `$D2<>""` or `ISNUMBER($D2)` inside `AND(...)` |
| Only one column highlights | Missing `$` before the column letter (`C2` instead of `$C2`) | Lock the tested column with `$C2` and leave row relative |
| Rule returns no color even when text matches | Trailing spaces, numbers stored as text, or conflicting higher rule | Run `TRIM()`, convert text numbers to values, and check rule order in **Manage Rules** |
| `Applies to` splits into dozens of fragments | Cut-and-paste operations over formatted rows | Clear rules from selected cells, reapply once to `$A$2:$F$100`, and paste values only going forward |
| Workbook lags during scrolling | Rules reference entire columns (`$A:$F`) with `COUNTIF` or `SUBTOTAL` | Bound ranges tightly (e.g., `$A$2:$F$5000`) or use an Excel Table |

## Frequently Asked Questions

### Why is my conditional formatting highlighting the wrong row?
Your formula row reference does not match the first row in the **Applies to** box. For example, if **Applies to** starts at `$A$2:$F$100` but the formula tests `$C1="Overdue"`, Excel shifts every highlight down by one row. Open **Manage Rules**, confirm both start on row `2`, and click **Apply**.

### Why do blank cells get highlighted as overdue dates?
Excel stores dates as serial numbers starting from January 1, 1900, and treats an empty cell as `0` in numeric comparisons. Because `0` is always less than `TODAY()`, a rule like `=$D2<TODAY()` highlights blank rows. Wrap the check in `=AND($D2<>"",$D2<TODAY())` or `=AND(ISNUMBER($D2),$D2<TODAY())` to skip blanks and header text.

### Should I use ISBLANK(A2) or A2="" to highlight empty cells?
Use `A2=""` for most office trackers. `ISBLANK(A2)` returns `TRUE` only when a cell is completely empty, so it misses cells containing formulas that output an empty string (`""`). `A2=""` catches both truly blank cells and empty formula results.

### Why do my rules stop working or slow down Excel on large spreadsheets?
Rules containing `COUNTIF`, `COUNTIFS`, `SEARCH`, or `TODAY()` recalculate frequently, so applying them to full columns (`A:F`, over 1 million rows each) quickly stalls Excel. Limit **Applies to** and lookup ranges to your real dataset bounds—or convert the range into an Excel Table (`Ctrl + T`) so formatting expands automatically row by row without wasted cells.
