---
title: "VS Code Terminal, Git & Debugging Shortcuts Cheat Sheet"
slug: "vs-code-integrated-terminal-debugging-shortcuts"
category: "dev-tools"
description: "Master VS Code with this high-density cheat sheet for integrated terminal management, Git shortcuts, and advanced launch.json debugging."
date: "2026-12-26"
reading_time: "7 min read"
source: "gemini"
keywords:
  - "vs code terminal shortcuts"
  - "git shortcuts vscode"
  - "debug launch json"
  - "vscode keyboard shortcuts"
  - "integrated terminal commands"
pin_highlights:
  - "Master VS Code integrated terminal and split pane shortcuts instantly."
  - "Streamline source control workflows with essential Git keybindings."
  - "Configure launch.json and debug node, python, or web apps like a pro."
---

This zero-fluff reference guide delivers the essential keyboard shortcuts, terminal commands, and configuration snippets needed to optimize your Visual Studio Code workflow. Eliminate context switching and accelerate your development cycle with these copy-ready setups for terminal management, source control, and debugging.

## Integrated Terminal & Navigation Shortcuts

The built-in terminal is a core component of your daily editor workflow. Mastering terminal navigation lets you manage multiple command-line sessions without ever lifting your hands from the home row. Use Ctrl+` to toggle the visibility of the primary terminal panel instantly, or press Ctrl+Shift+` to spin up a brand new independent terminal instance within your active workspace.

| Action / Command | Windows / Linux Shortcut | macOS Shortcut | Description |
| :--- | :--- | :--- | :--- |
| Toggle Terminal | Ctrl + ` | Ctrl + ` | Show or hide the bottom integrated terminal panel. |
| New Terminal | Ctrl + Shift + ` | Cmd + Shift + ` | Create an additional independent terminal shell instance. |
| Split Terminal | Ctrl + Shift + 5 | Cmd + Shift + 5 | Split the current active terminal pane horizontally or vertically. |
| Focus Next Pane | Alt + Right / Down | Option + Right / Down | Switch focus to the next split terminal pane in the view. |
| Clear Terminal | Ctrl + L | Cmd + K | Clear the entire terminal viewport history instantly. |

## Step-by-Step: Configuring Advanced Debugging with launch.json

When standard console logging fails, you need a robust debugging setup to step through execution, inspect closures, and evaluate expressions dynamically. Follow these steps to establish a reliable launch configuration.

1. Open your project workspace in Visual Studio Code and navigate to the Run and Debug view by pressing Ctrl+Shift+D or Cmd+Shift+D.
2. Click the 'create a launch.json file' link if one does not exist, or click the gear icon at the top of the Run and Debug pane.
3. Select your target runtime environment (e.g., Node.js, Python, Chrome) from the dropdown list to generate the baseline template.
4. Replace the default configuration block with a customized, robust setup tailored to your application architecture. Use the configuration template below for reference.

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "type": "node",
      "request": "launch",
      "name": "Launch Program",
      "skipFiles": [
        "<node_internals>/**"
      ],
      "program": "${workspaceFolder}/app.js",
      "env": {
        "NODE_ENV": "development"
      },
      "console": "integratedTerminal"
    }
  ]
}
```

5. Press F5 to initiate your debugging session, hit F9 to toggle a breakpoint on the current cursor line, and use F10 to step over function calls without diving into internal implementations.

## Troubleshooting Common Workflow Mistakes

Even experienced developers occasionally run into friction points regarding terminal focus, shell paths, or misplaced debugger breakpoints. Review the troubleshooting matrix below to resolve these common hurdles quickly.

| Common Issue / Symptom | Root Cause | Corrective Action |
| :--- | :--- | :--- |
| Terminal commands go to editor | Focus is trapped inside the text editor window | Press Ctrl+` to shift focus directly back into the active terminal shell. |
| Breakpoints unverified in debugger | Sourcemaps missing or file path mismatch | Ensure sourceMapPathOverrides are correctly mapped in your launch.json file. |
| Wrong default shell opens | VS Code defaults to PowerShell or legacy cmd | Modify the terminal.integrated.defaultProfile.windows setting in settings.json. |
| Git changes not reflecting | Source control auto-fetch is disabled | Run git fetch inside the integrated terminal or enable auto-fetch in settings. |

> **Pro Tip:** Create custom keybindings for your most frequently used terminal commands by opening Keyboard Shortcuts (Ctrl+K Ctrl+S), searching for 'Terminal: Focus', and assigning a dedicated mnemonic shortcut like Ctrl+T for instant navigation.

## Frequently Asked Questions

### How do I change the default shell in the VS Code terminal?
Open the Command Palette using Ctrl+Shift+P (or Cmd+Shift+P on macOS), type 'Terminal: Select Default Profile', and choose your preferred shell environment such as Git Bash, PowerShell, Zsh, or Command Prompt from the interactive list.

### Why are my breakpoints not hitting during a debugging session?
Unverified breakpoints usually indicate a mismatch between the running compiled code and your source files. Verify that source maps are properly enabled in your compiler or bundler settings, and check that the program path in your launch.json configuration points to the correct entry file.

### Can I run multiple terminal instances side by side?
Yes. You can split the current terminal instance horizontally or vertically by clicking the split icon in the terminal toolbar or by using the Ctrl+Shift+5 shortcut. You can also navigate between these independent split panes seamlessly using keyboard shortcuts.

### How do I pass command-line arguments to my script via launch.json?
To pass arguments to your application during debugging, add the args array property directly inside your specific configuration object within launch.json, listing each argument as a separate string element within the array.
