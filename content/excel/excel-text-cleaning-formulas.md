---
title: "Excel Text Cleaning Cheat Sheet: TEXTSPLIT, TRIM, CLEAN, LEFT & XMATCH"
slug: "excel-text-cleaning-formulas"
category: "excel"
description: "Fix messy CSV imports and web-scraped spreadsheets fast with Excel TRIM, CLEAN, SUBSTITUTE, TEXTSPLIT, TEXTBEFORE, TEXTAFTER, and PROPER."
date: "2026-12-24"
reading_time: "6 min read"
keywords:
  - excel text cleaning formulas
  - excel remove non breaking spaces char 160
  - textsplit textbefore textafter cheat sheet
  - excel trim clean substitute
pin_highlights:
  - "Remove hidden web spaces: =TRIM(CLEAN(SUBSTITUTE(A2, CHAR(160), \" \")))"
  - "Split on delimiters instantly: =TEXTSPLIT(A2, \", \")"
  - "Extract email domain: =TEXTAFTER(A2, \"@\")"
  - "Extract first name: =TEXTBEFORE(A2, \" \")"
  - "Fix casing with PROPER(), UPPER(), or LOWER()"
---

Dirty text imported from CRMs, PDFs, or web portals is the #1 reason `XLOOKUP`, `SUMIFS`, and PivotTables fail to match identical-looking names. Use this formula cheat sheet to clean whitespace, invisible characters, casing, and delimited fields in seconds.

## Essential Excel Text Functions Reference Table

| Function | Syntax | What It Does |
| --- | --- | --- |
| `TRIM` | `=TRIM(A2)` | Strips leading, trailing, and repeated internal standard spaces (ASCII 32). |
| `CLEAN` | `=CLEAN(A2)` | Removes non-printable control characters (ASCII 0–31, including line breaks `CHAR(10)`). |
| `SUBSTITUTE` | `=SUBSTITUTE(A2, old, new)` | Replaces specific characters, such as non-breaking HTML spaces `CHAR(160)`. |
| `TEXTBEFORE` | `=TEXTBEFORE(A2, "@")` | Returns everything before a delimiter (Microsoft 365 / Excel 2024). |
| `TEXTAFTER` | `=TEXTAFTER(A2, "@")` | Returns everything after a delimiter. |
| `TEXTSPLIT` | `=TEXTSPLIT(A2, ",")` | Splits one cell into multiple columns or rows dynamically. |
| `PROPER` | `=PROPER(A2)` | Capitalizes the first letter of each word (`"john doe"` &rarr; `"John Doe"`). |
| `VALUE` | `=VALUE(A2)` | Converts cleaned numeric text (`"$1,250.50"`) back into a real number. |

## Step-by-Step: The Universal Text-Sanitizing Pipeline

When a lookup still returns `#N/A` even after `TRIM`, the culprit is almost always an invisible non-breaking space (`CHAR(160)`, copied from web pages or Outlook) or embedded line break.

1. **Replace `CHAR(160)` with regular spaces** using `SUBSTITUTE`.
2. **Strip hidden control characters** with `CLEAN`.
3. **Collapse extra spaces** with `TRIM` (and optionally standardize casing with `PROPER` or `LOWER` for emails):

```excel
=TRIM(CLEAN(SUBSTITUTE(A2, CHAR(160), " ")))
```

4. **Convert cleaned cells to static values**: Copy the helper column &rarr; right-click &rarr; **Paste Values** (`Ctrl + Shift + V` in Microsoft 365, or `Alt + E, S, V`).
5. **Verify exact character length** with `=LEN(B2)` to confirm hidden padding is gone.

## Copy-Ready Extraction Recipes

### Extract First Name & Last Name (Modern Excel)

```excel
=TEXTBEFORE(TRIM(A2), " ")
=TEXTAFTER(TRIM(A2), " ", -1)
```

*(Setting `instance_num` to `-1` grabs the final word cleanly even when someone has a middle name.)*

### Extract First Name & Last Name (All Excel Versions)

```excel
=LEFT(TRIM(A2), FIND(" ", TRIM(A2)) - 1)
=RIGHT(TRIM(A2), LEN(TRIM(A2)) - FIND(" ", TRIM(A2)))
```

### Extract Email Domain and Normalize to Lowercase

```excel
=LOWER(TEXTAFTER(TRIM(A2), "@"))
```

### Split Comma-Separated Tags into Columns

```excel
=TRIM(TEXTSPLIT(A2, ","))
```

### Strip Currency Symbols & Convert Text to Numbers

```excel
=VALUE(TRIM(SUBSTITUTE(SUBSTITUTE(A2, "$", ""), CHAR(160), "")))
```

## Frequently Asked Questions

### Why didn't TRIM remove the space at the end of my cell?
`TRIM` only removes ASCII space character `32`. Text copied from websites, Slack, or PDFs frequently contains Unicode non-breaking spaces (`CHAR(160)`). Always wrap `SUBSTITUTE(A2, CHAR(160), " ")` inside `TRIM()`.

### How do I remove line breaks inside a cell without jamming two words together?
`CLEAN` deletes line breaks completely, which turns `"Line1\nLine2"` into `"Line1Line2"`. Instead, replace line breaks with a space first: `=TRIM(SUBSTITUTE(A2, CHAR(10), " "))`.

### What is the difference between FIND and SEARCH?
`FIND` is **case-sensitive** and does not allow wildcards. `SEARCH` is **case-insensitive** and supports `*` and `?` wildcards. Use `SEARCH` unless letter casing matters.

### How do I pad short IDs with leading zeros (e.g., `42` to `00042`)?
Use `TEXT(A2, "00000")`. This turns any integer into a fixed 5-character text code while preserving leading zeros for CSV exports.
