---
title: "Fix 100% Disk, High CPU & RAM Usage in Windows 11"
slug: "windows-11-high-ram-cpu-usage-fix"
category: "windows-11"
description: "Diagnose and fix high CPU, 100% disk spikes, and runaway memory usage in Windows 11 with a culprit table, startup cleanup, SysMain checks, and PowerShell commands."
date: "2026-12-24"
reading_time: "6 min read"
keywords:
  - windows 11 high ram usage fix
  - windows 11 100 disk usage fix
  - high cpu usage antimalware service executable
  - sysmain windows 11 disable
pin_highlights:
  - "Sort Task Manager by CPU, Memory, and Disk to spot the real culprit"
  - "Disable heavy Startup apps in Task Manager -> Startup apps"
  - "Exclude dev/build folders from Defender if MsMpEng.exe spikes CPU"
  - "Turn off Startup/Memory bloat and check Virtual Memory pagefile"
  - "Use Resource Monitor (resmon) to see exact files hitting 100% disk"
---

When Windows 11 feels sluggish, fans spin loudly at idle, or RAM sits above 85% with only a few tabs open, guessing blindly wastes time. Identify the exact offending process first, then apply the targeted fix below.

## Top Windows 11 CPU, RAM & Disk Culprits Table

| Process Name | Resource Spiked | What It Is | Safe Fix |
| --- | --- | --- | --- |
| `MsMpEng.exe` | CPU & Disk | Windows Defender Antimalware Service | Let active scan finish; add folder exclusions for trusted code/build directories; reschedule Defender scans. |
| `SysMain` (`svchost.exe`) | Disk (esp. HDD) | App prefetcher service | Keep enabled on SSDs if quiet; disable if an older HDD stays pegged at 100%. |
| `SearchIndexer.exe` | CPU & Disk | Windows Search file indexing | Rebuild the search index or exclude massive archive/backup drives. |
| `TiWorker.exe` | CPU & Disk | Windows Modules Installer (Updates) | Normal right after updates; wait 10–15 minutes and reboot so pending updates complete. |
| `dwm.exe` | RAM & GPU | Desktop Window Manager | Update GPU drivers (Intel/AMD/NVIDIA) to fix known memory leaks. |
| `wsappx` | CPU & Disk | Microsoft Store background app updates | Disable auto app updates in Microsoft Store settings if on a low-end PC. |

## Step-by-Step Performance Rescue Plan

### Step 1: Trim Startup Apps & Background Bloat

1. Press **Ctrl + Shift + Esc** &rarr; open **Startup apps** in the left sidebar.
2. Sort by **Startup impact** (High first).
3. Right-click non-essential launchers (Teams, Spotify, Adobe updater, Steam, OneDrive if unused, RGB utilities) and select **Disable**.
4. Open **Settings &rarr; Apps &rarr; Installed apps** and remove duplicate utilities or preinstalled bloatware you never open.

### Step 2: Inspect Exact Disk Activity with Resource Monitor

Task Manager only shows process totals; **Resource Monitor** shows the exact file path hammering your drive.

1. Press **Win + R**, type `resmon`, and press **Enter**.
2. Click the **Disk** tab and expand **Disk Activity**.
3. Click the **Total (B/sec)** column header to sort highest first and verify which file or service is saturating I/O.

### Step 3: Check Power Plan & Minimum Processor State

Sometimes a misconfigured power plan locks the CPU at low clocks (causing 100% CPU on simple tasks) or max voltage continuously.

1. Open **Terminal (Admin)** and inspect active power schemes:

```powershell
powercfg /list
```

2. Switch to **Balanced** (best for modern Intel/AMD boost clocks on Windows 11):

```powershell
powercfg /setactive SCHEME_BALANCED
```

### Step 4: Fix Search Indexer Loops & SysMain on HDDs

If `SearchIndexer.exe` runs nonstop for hours, rebuild the index cleanly:

1. Open **Settings &rarr; Privacy & security &rarr; Searching Windows**.
2. Click **Advanced indexing options &rarr; Advanced &rarr; Rebuild**.

If you still run Windows 11 on a spinning hard drive (HDD) and `SysMain` locks disk usage at 100%, test disabling it from **Terminal (Admin)**:

```powershell
Stop-Service -Name "SysMain" -Force
Set-Service -Name "SysMain" -StartupType Disabled
```

*(On NVMe/SATA SSDs, you can re-enable it anytime with `Set-Service -Name "SysMain" -StartupType Automatic`.)*

### Step 5: Verify Pagefile & Check for Non-Paged Pool Memory Leaks

1. Open **Task Manager &rarr; Performance &rarr; Memory** and inspect **Non-paged pool** at the bottom.
2. Healthy systems sit between `300 MB` and `1.5 GB`. If Non-paged pool climbs above `3–4 GB`, a network or killer Wi-Fi/Ethernet driver has a kernel memory leak — update your motherboard NIC/Wi-Fi and GPU drivers directly from the manufacturer.
3. Press **Win + R** &rarr; `sysdm.cpl` &rarr; **Advanced** &rarr; **Performance Settings** &rarr; **Advanced** &rarr; **Virtual memory Change** and verify **Automatically manage paging file size for all drives** is checked.

> **Important:** High RAM usage by itself (e.g., 55–70% cached) is normal in Windows 11 because Windows caches frequently used files in **Standby** memory and releases it instantly when apps need RAM. Worry only when **Available** memory approaches zero and disk paging spikes.

## Frequently Asked Questions

### Is it safe to disable Windows Defender (`MsMpEng.exe`) to lower CPU usage?
No — never permanently disable antivirus protection. Instead, open **Windows Security &rarr; Virus & threat protection &rarr; Manage settings &rarr; Exclusions** and exclude only trusted local developer build folders (such as `node_modules` or build caches) if Defender scans them repeatedly during compiles.

### Why does Task Manager show 50% RAM used when the Processes list adds up to much less?
The Processes tab shows private working sets, excluding kernel paged/non-paged pools, hardware-reserved GPU memory, and WSL2/Hyper-V VM allocations. Check **Performance &rarr; Memory** or **Resource Monitor &rarr; Memory** for the complete breakdown.

### Does disabling Fast Startup help with weird RAM and uptime bugs?
Yes. With Fast Startup enabled, clicking Shut Down hibernates the Windows kernel instead of doing a clean boot, letting driver leaks accumulate for weeks. Click **Restart** once a week, or disable Fast Startup under **Control Panel &rarr; Power Options &rarr; Choose what the power buttons do**.

### Should I use third-party "RAM Cleaner" utilities?
No. RAM cleaners force Windows to flush useful Standby file caches to disk, which briefly lowers the percentage meter in Task Manager while making your PC noticeably *slower* as apps re-read data from disk.
