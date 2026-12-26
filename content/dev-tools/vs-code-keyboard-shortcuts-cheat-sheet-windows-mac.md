---
title: "VS Code Keyboard Shortcuts Cheat Sheet: Editing, Navigation & Multi-Cursor"
slug: "vs-code-keyboard-shortcuts-cheat-sheet-windows-mac"
category: "dev-tools"
description: "Master VS Code keyboard shortcuts for Windows, Linux, and macOS with verified tables for navigation, line editing, multi-cursor selection, and keybindings."
date: "2026-12-26"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "vs code keyboard shortcuts cheat sheet"
  - "vs code multi cursor shortcuts"
  - "vs code navigation shortcuts windows mac"
  - "visual studio code keybindings"
  - "vs code editing shortcuts"
pin_highlights:
  - "Jump to any file, symbol, or command instantly with Ctrl+P & Ctrl+Shift+P"
  - "Edit matching tokens simultaneously using Ctrl+D and Ctrl+Shift+L"
  - "Reorder lines and blocks fast with Alt+Up/Down without cut-and-paste"
---

This desk reference maps the highest-impact Visual Studio Code keyboard shortcuts across Windows, Linux, and macOS so you can navigate files, manipulate lines, and edit multiple occurrences without touching the mouse. Every chord below reflects default VS Code keybindings—calling out Linux differences where they diverge from Windows—and pairs directly with the refactoring workflow and `keybindings.json` snippets below.

## Command Palette & Fast Navigation

Use these chords to move across files, symbols, definitions, and panels faster than clicking through the Explorer tree.

| Action | Windows / Linux | macOS | Practical Example / Use Case |
| :--- | :--- | :--- | :--- |
| Open Command Palette | `Ctrl+Shift+P` | `Cmd+Shift+P` | Run any command, e.g., `Format Document` or `Reload Window` |
| Quick Open file | `Ctrl+P` | `Cmd+P` | Type `auth.ts:42` to open a file straight at line 42 |
| Go to symbol in file | `Ctrl+Shift+O` | `Cmd+Shift+O` | Add `:` after `@` (`@:`) to group functions, classes, and vars |
| Go to symbol in workspace | `Ctrl+T` | `Cmd+T` | Jump to `UserService` across the entire repository |
| Go to line number | `Ctrl+G` | `Ctrl+G` | Jump directly to line `128` from a compiler error or stack trace |
| Go to definition | `F12` | `F12` | Jump from a function call straight to its declaration |
| Peek definition | `Alt+F12` | `Opt+F12` | Inspect a type or helper inline without leaving your current file |
| Navigate back / forward | `Alt+Left` / `Alt+Right` (Linux: `Ctrl+Alt+-` / `Ctrl+Shift+-`) | `Ctrl+-` / `Ctrl+Shift+-` | Bounce back after jumping via `F12` into another module |
| Toggle integrated terminal | ``Ctrl+` `` | ``Ctrl+` `` | Show or hide the shell panel while keeping editor focus close |
| Toggle Primary Side Bar | `Ctrl+B` | `Cmd+B` | Reclaim horizontal space for split diffs or wide tables |
| Search across all files | `Ctrl+Shift+F` | `Cmd+Shift+F` | Find every import or config key with regex and include globs |

## Core Editing & Line Manipulation

Most line edits never require highlighting text first. Put the cursor anywhere on a line and trigger these shortcuts directly.

| Action | Windows / Linux | macOS | Practical Example / Use Case |
| :--- | :--- | :--- | :--- |
| Move line or block up | `Alt+Up` | `Opt+Up` | Shift an `import`, object key, or selected `if` block upward |
| Move line or block down | `Alt+Down` | `Opt+Down` | Push a test case below setup boilerplate without cut-and-paste |
| Copy line up / down | `Shift+Alt+Up` / `Down` (Linux: `Ctrl+Shift+Alt+Up` / `Down`) | `Shift+Opt+Up` / `Down` | Duplicate an env entry or JSX prop and change one value |
| Delete entire line | `Ctrl+Shift+K` | `Cmd+Shift+K` | Remove dead statements cleanly without trailing blank lines |
| Insert line below / above | `Ctrl+Enter` / `Ctrl+Shift+Enter` | `Cmd+Enter` / `Cmd+Shift+Enter` | Break out from mid-line to start a new line immediately |
| Toggle line comment | `Ctrl+/` | `Cmd+/` | Comment or uncomment one line or every line in a selection |
| Toggle block comment | `Shift+Alt+A` (Linux: `Ctrl+Shift+A`) | `Shift+Opt+A` | Wrap an inline expression like `/* timeoutMs */` |
| Jump to matching bracket | `Ctrl+Shift+\` | `Cmd+Shift+\` | Leap from an opening `{` to its closing `}` in long functions |
| Indent / outdent line | `Ctrl+]` / `Ctrl+[` | `Cmd+]` / `Cmd+[` | Fix nesting anywhere on the line without moving to column 1 |
| Format entire document | `Shift+Alt+F` (Linux: `Ctrl+Shift+I`) | `Shift+Opt+F` | Apply Prettier, ESLint, or language formatter on demand |
| Select entire line | `Ctrl+L` | `Cmd+L` | Press repeatedly to expand selection down one line at a time |
| Cut / copy current line | `Ctrl+X` / `Ctrl+C` | `Cmd+X` / `Cmd+C` | Works with nothing selected; grabs the line plus newline |

## Multi-Cursor & Smart Selection

Combine incremental selection with parallel cursors to replace repetitive edits in seconds instead of running regex find-and-replace.

| Action | Windows / Linux | macOS | Practical Example / Use Case |
| :--- | :--- | :--- | :--- |
| Select word / add next match | `Ctrl+D` | `Cmd+D` | Add cursors one occurrence at a time for targeted edits |
| Skip last match, find next | `Ctrl+K Ctrl+D` | `Cmd+K Cmd+D` | Keep current cursors but jump past an unwanted `Ctrl+D` match |
| Undo last cursor action | `Ctrl+U` | `Cmd+U` | Step back one cursor or selection without undoing typed text |
| Select all occurrences in file | `Ctrl+Shift+L` | `Cmd+Shift+L` | Highlight a token and edit every match in the active file at once |
| Add cursor above / below | `Ctrl+Alt+Up` / `Down` (Linux: `Shift+Alt+Up` / `Down`) | `Opt+Cmd+Up` / `Down` | Edit aligned columns in CSV, SQL, JSON, or CSS declarations |
| Add cursor at click | `Alt+Click` | `Opt+Click` | Drop cursors manually on scattered lines for one-off tweaks |
| Cursors at line ends | `Shift+Alt+I` | `Shift+Opt+I` | Select lines, then append `;` or `,` to every line simultaneously |
| Column (box) selection | `Shift+Alt+Drag` | `Shift+Opt+Drag` | Select a rectangular text block vertically across lines |
| Expand / shrink selection | `Shift+Alt+Right` / `Left` | `Ctrl+Shift+Cmd+Right` / `Left` | Grow selection semantically from word to quotes to block |

## Step-by-Step: Fast Refactoring Workflow

This five-step sequence renames selected variables while skipping a commented entry, reorders a line, appends trailing semicolons, and swaps the environment host using only keyboard chords.

1. Open the target file with `Ctrl+P` (`Cmd+P` on macOS), type `config.ts`, and press `Enter`.
2. Place your cursor inside `api_url` on the first line (with nothing selected, so whole-word matching stays active):

```ts
const api_url = "https://v1.example.com/users"
const api_url = "https://v1.example.com/orders"
// const api_url = "https://old.example.com/ping"
const api_url = "https://v1.example.com/billing"
```

3. Press `Ctrl+D` (`Cmd+D`) to select the first `api_url`, press `Ctrl+D` twice more to reach the commented line's `api_url`, then press `Ctrl+K Ctrl+D` (`Cmd+K Cmd+D`) to skip the commented line and grab the `billing` match. Type `endpointUrl` once to rename only the three active variables.
4. To move the commented line to the bottom of the block, place your cursor on that line and press `Alt+Down` (`Opt+Down`). Use `Alt+Up` (`Opt+Up`) anytime you need to move a line or highlighted block upward.
5. Select the three active `const endpointUrl = ...` lines, press `Shift+Alt+I` (`Shift+Opt+I`) to place a cursor at the end of each line, and type `;`. Finally, press `Esc` to collapse to one cursor, highlight `v1.example.com`, and press `Ctrl+Shift+L` (`Cmd+Shift+L`) to swap every occurrence of that host across the active file at once.

To inspect your edits against the last commit directly in the integrated terminal, run:

```bash
git diff HEAD -- config.ts
```

To open side-by-side Git diffs directly in VS Code (since `code --diff` requires two file paths on disk, not a Git ref), configure VS Code as your difftool once:

```bash
git config --global diff.tool vscode
git config --global difftool.vscode.cmd 'code --wait --diff "$LOCAL" "$REMOTE"'
git difftool HEAD -- config.ts
```

## Step-by-Step: Customize & Back Up Your keybindings.json

When a default shortcut conflicts with your OS or lacks a chord you use constantly, override it in `keybindings.json`.

1. Press `Ctrl+Shift+P` (`Cmd+Shift+P`) to open the Command Palette.
2. Type `Preferences: Open Keyboard Shortcuts (JSON)` and press `Enter`.
3. Add custom bindings inside the top-level JSON array. The example below binds `Join Lines` to `Ctrl+Shift+J`, removes the default `Ctrl+Shift+W` close-window binding (use `cmd+shift+w` on macOS), and adds an uppercase command scoped to editable text:

```json
[
  {
    "key": "ctrl+shift+j",
    "command": "editor.action.joinLines",
    "when": "editorTextFocus && !editorReadonly"
  },
  {
    "key": "ctrl+shift+w",
    "command": "-workbench.action.closeWindow"
  },
  {
    "key": "ctrl+alt+u",
    "command": "editor.action.transformToUppercase",
    "when": "editorTextFocus && !editorReadonly"
  }
]
```

4. Save the file and test for collisions anytime via `Ctrl+Shift+P` -> `Preferences: Open Keyboard Shortcuts` using the Record Keys icon. Back up your user keybindings from the right OS path:

```bash
# Linux
cp "$HOME/.config/Code/User/keybindings.json" "$HOME/dotfiles/vscode-keybindings.json"

# macOS
cp "$HOME/Library/Application Support/Code/User/keybindings.json" "$HOME/dotfiles/vscode-keybindings.json"
```

```powershell
# Windows 11 (PowerShell)
Copy-Item "$env:APPDATA\Code\User\keybindings.json" "$HOME\dotfiles\vscode-keybindings.json"
```

## Troubleshooting & Common Mistakes

| Issue / Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| Add-cursor shortcut does nothing or flips workspace/display | Windows GPU/OS hotkeys intercept `Ctrl+Alt+Up` / `Down`, or Linux uses `Shift+Alt+Up` / `Down` by default | Disable conflicting OS/GPU hotkeys or rebind `editor.action.insertCursorAbove` / `Below` |
| `Ctrl+D` matches substrings inside longer words | Starting with an active text selection disables whole-word matching | Clear the selection (`Esc`), place the caret inside the word, then press `Ctrl+D` |
| `Alt+Up` / `Alt+Down` does nothing or triggers menu focus | Remote desktop / VM swallows `Alt`, or another extension owns the chord | Inspect the chord via `Ctrl+Shift+P` -> `Preferences: Open Keyboard Shortcuts` and rebind if needed |
| `Ctrl+Shift+L` edits unintended matches far below | `Ctrl+Shift+L` scans the entire active file, not just your viewport | Use `Ctrl+D` with `Ctrl+K Ctrl+D` for selective edits, or Find in Selection (`Alt+L` / `Opt+Cmd+L` in Find widget) |
| `Esc` does not collapse multiple cursors | Autocomplete or parameter hints popup is open and captures the first `Esc` | Press `Esc` twice: once to dismiss IntelliSense, once to return to a single cursor |
| Default chords changed unexpectedly | Keymap extension (Vim, JetBrains, Sublime) overrides built-in mappings | Open Extensions (`Ctrl+Shift+X` / `Cmd+Shift+X`), search `@category:"Keymaps"`, and disable conflicting packs |

> **Pro Tip:** `Ctrl+P` (`Cmd+P`) acts as a universal navigation hub based on its first character: leave it blank for files, type `>` for the Command Palette (`Ctrl+Shift+P`), `:` for line numbers, `@` for file symbols (`@:` to group by category), `#` for workspace symbols, and `edt ` (with trailing space) to filter open editor tabs. With multiple cursors on uneven lines, press `Ctrl+Right` (`Opt+Right`) to jump by word boundary without selecting—or add `Shift` to select by word—so every cursor aligns on the same token.

## Frequently Asked Questions

### What is the difference between Ctrl+Shift+L and F2 Rename Symbol?

`Ctrl+Shift+L` (`Cmd+Shift+L`) performs a literal text selection of every matching occurrence inside the active file only, making it ideal for strings, comments, CSS classes, or config keys. `F2` triggers the language server's semantic Rename Symbol refactoring, which safely updates imports and references across multiple files while leaving unrelated identically named tokens untouched.

### How do I skip a match when selecting occurrences with Ctrl+D?

After `Ctrl+D` (`Cmd+D`) highlights an occurrence you do not want to edit, press `Ctrl+K` followed immediately by `Ctrl+D` (`Cmd+K Cmd+D` on macOS). VS Code drops that last match and jumps straight to the next occurrence while preserving every previously placed cursor.

### Why does Ctrl+Alt+Up not add a multi-cursor on Linux or macOS?

Only Windows binds multi-cursor insertion to `Ctrl+Alt+Up` / `Ctrl+Alt+Down` by default. Linux uses `Shift+Alt+Up` / `Shift+Alt+Down`, and macOS uses `Opt+Cmd+Up` / `Opt+Cmd+Down` (since `Ctrl+Up` / `Down` is reserved for Mission Control). If your desktop environment still intercepts the chord, use `Alt+Click` (`Opt+Click`) or `Shift+Alt+Drag` (`Shift+Opt+Drag`) as an instant fallback, or rebind the action in `keybindings.json`.

### How can I check which command or extension hijacked a VS Code shortcut?

Open the Command Palette with `Ctrl+Shift+P` (`Cmd+Shift+P`), run `Preferences: Open Keyboard Shortcuts`, and click the Record Keys icon on the right side of the search box (or press `Alt+K` / `Opt+K` while focused in the search box). Press the problematic chord to inspect every bound command, its `Source` column (Default vs. User vs. Extension), and its active `When` context expression.
