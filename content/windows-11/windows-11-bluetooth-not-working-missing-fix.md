---
title: "Fix Bluetooth Missing or Not Connecting in Windows 11"
slug: "windows-11-bluetooth-not-working-missing-fix"
category: "windows-11"
description: "Fix missing or broken Bluetooth in Windows 11 fast. Restart bthserv, reset adapters in Device Manager, run PowerShell checks, and resolve pairing errors."
date: "2026-12-25"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "windows 11 bluetooth disappeared or not connecting fix"
  - "bluetooth missing windows 11"
  - "restart bthserv powershell"
  - "windows 11 bluetooth toggle missing"
  - "devmgmt.msc bluetooth adapter fix"
  - "windows 11 bluetooth pairing error"
pin_highlights:
  - "Restart bthserv and set Bluetooth Support Service to Automatic."
  - "Run Get-PnpDevice -Class Bluetooth to spot hidden adapter errors."
  - "Disable Power Management sleep cutoff and drain residual power."
---

When Bluetooth disappears from Quick Settings or refuses to pair in Windows 11, the root cause is usually a stopped `bthserv` service, a suspended adapter, a broken driver stack, or residual capacitor charge on the motherboard. Use the diagnostic matrix and numbered steps below to isolate the fault and restore Bluetooth in under five minutes.

## Quick-Reference Diagnostic Matrix

| Symptom | Likely Cause | Fast Fix or Command | Where to Check |
| :--- | :--- | :--- | :--- |
| Bluetooth toggle completely missing | `bthserv` stopped or hardware radio hung | `Restart-Service bthserv` or full power drain | `services.msc` / `devmgmt.msc` |
| Yellow warning icon on adapter | Corrupted driver or Code 10 / Code 43 | Uninstall device, reboot, reinstall OEM driver | `devmgmt.msc` |
| Adapter missing even when hidden shown | Radio disabled in UEFI or USB bus drop | Enable Wireless/BT in UEFI; drain power | UEFI / BIOS settings |
| Paired device connects then drops | Aggressive power saving or stale profile | Disable power-off option; remove and re-pair | `devmgmt.msc` > Power Management |
| Mice work, no Bluetooth audio | Audio profile or gateway service hung | Restart `bthserv` and `BTAGService` | `mmsys.cpl` / Settings > System > Sound |
| Driver error after Windows Update | Generic driver replaced vendor stack | Install OEM Intel, Realtek, or MediaTek driver | `Get-PnpDevice -Class Bluetooth` |

## Step-by-Step Fix for Missing or Broken Bluetooth

Run all PowerShell and Command Prompt commands from an elevated terminal (**Win + X** > **Terminal (Admin)**).

### 1. Audit Bluetooth Hardware Status in PowerShell

Check whether Windows detects the Bluetooth radio and any previously paired devices—including disconnected (`Present: False`) or errored entries.

```powershell
Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | Select-Object Present, Status, FriendlyName, InstanceId | Format-Table -AutoSize

# Filter to errored, unknown, or disconnected Bluetooth entries
Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | Where-Object { $_.Status -ne "OK" } | Format-Table Present, Status, FriendlyName, InstanceId -AutoSize
```

- **Status: `OK` and `Present: True`:** Hardware is recognized; jump to **Step 2** and **Step 6**.
- **Status: `Error` or `Unknown`:** Driver, disablement, or power-state failure; continue to **Step 3** and **Step 4**.
- **Empty output (or a `No MSFT_PnPDevice objects found` error without `-ErrorAction`):** Windows cannot see any Bluetooth radio on the internal USB bus; check **Universal Serial Bus controllers** in `devmgmt.msc` for *Unknown USB Device (Device Descriptor Request Failed)* and jump to **Step 5**.

### 2. Restart and Configure Core Bluetooth Services

Open `services.msc` via **Win + R** and inspect **Bluetooth Support Service** (`bthserv`), **Bluetooth Audio Gateway Service** (`BTAGService`), **Device Association Service** (`DeviceAssociationService`), and the per-user **Bluetooth User Support Service** (`BluetoothUserService_<suffix>`). The last three default to `Manual (Trigger Start)` and may legitimately show **Stopped** when idle. Reset `bthserv` and lock its startup mode to **Automatic** with PowerShell:

```powershell
# Ensure Bluetooth Support Service starts automatically and restart it
Set-Service -Name bthserv -StartupType Automatic
Restart-Service bthserv -Force

# Restart audio gateway and check Bluetooth service states
Restart-Service BTAGService -Force
Get-Service bthserv, BTAGService, DeviceAssociationService, BluetoothUserService* | Format-Table Name, Status, StartType -AutoSize
```

If you prefer classic Command Prompt, run each line separately (do **not** chain `net stop` with `&&`, because `net stop` exits with error code 2 if `bthserv` is already stopped, which skips `net start`):

```cmd
sc config bthserv start= auto
net stop bthserv /y
net start bthserv
```

Note the required space after `start=` in `sc config`.

### 3. Reset the Adapter and Power Settings in Device Manager

1. Press **Win + R**, type `devmgmt.msc`, and press **Enter**.
2. Click **View** > **Show hidden devices**.
3. Expand **Bluetooth** and locate the primary wireless adapter (for example, *Intel(R) Wireless Bluetooth(R)*, *Realtek Bluetooth Adapter*, or *MediaTek Bluetooth Adapter*).
4. Right-click the adapter and select **Uninstall device**. Leave *Attempt to remove the driver for this device* **unchecked** on the first try so Windows reloads the existing stack automatically after reboot.
5. Restart the PC (use **Restart**, not **Shut down**).
6. Reopen `devmgmt.msc`, double-click the freshly detected adapter, open the **Power Management** tab (omitted on some Modern Standby laptops), and uncheck **Allow the computer to turn off this device to save power**. Doing this *after* uninstalling prevents Windows from resetting the checkbox during re-enumeration.

### 4. Inspect Error Codes and Force a Device Rescan

If the adapter still is not `OK`, query its exact PnP problem code and force Windows to re-enumerate hardware without rebooting.

```powershell
# Print PnP problem codes for any Bluetooth device not in OK state
Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | Where-Object { $_.Status -ne "OK" } | ForEach-Object {
    $code = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName "DEVPKEY_Device_ProblemCode" -ErrorAction SilentlyContinue).Data
    [PSCustomObject]@{ Present = $_.Present; Status = $_.Status; Code = $code; Name = $_.FriendlyName; InstanceId = $_.InstanceId }
} | Format-Table -AutoSize

# Trigger a hardware rescan
pnputil /scan-devices
```

Common codes: **10** = device cannot start (driver/hardware hang), **22** = manually disabled, **43** = driver reported a failure, and **45** = currently disconnected (normal for powered-off headsets). For Code **22**, run `Enable-PnpDevice -InstanceId "<InstanceId>" -Confirm:$false` or right-click **Enable device** in `devmgmt.msc`.

To restart a hung adapter directly by its `InstanceId`:

```cmd
pnputil /restart-device "USB\VID_8087&PID_0033\5&1234ABCD&0&10"
```

Replace the sample `InstanceId` with the exact string returned by `Get-PnpDevice -Class Bluetooth`. Always keep the double quotes—`&` is a reserved operator in both Command Prompt and PowerShell.

### 5. Perform a Full Power Drain (Cold EC Reset)

Most internal M.2 Wi-Fi/Bluetooth cards route Bluetooth over an internal USB 2.0 lane. A firmware hang can knock the radio off the bus completely, surviving normal Windows reboots and Fast Startup shutdowns.

1. Run a full shutdown that bypasses Fast Startup:

```cmd
shutdown /s /f /t 0
```

2. Unplug the power cable, docks, and all USB devices (on desktops, flip the PSU switch off).
3. Hold the power button for **25 to 30 seconds** to drain residual capacitor charge and reset the Embedded Controller (EC).
4. Reconnect AC power, boot into Windows, and re-run `Get-PnpDevice -Class Bluetooth`.

### 6. Reinstall OEM Drivers and Repair System Files

If Bluetooth remains broken after the power drain:

1. Download the latest Bluetooth driver from your laptop or motherboard vendor—or directly from the radio chipset maker (Intel, Realtek, MediaTek, or Qualcomm)—**before** uninstalling anything.
2. Remove stuck devices in **Settings** > **Bluetooth & devices** > **Devices** > **More options (`...`)** > **Remove device**.
3. Run the OEM installer and reboot.
4. Repair potentially damaged system files (requires an active internet connection for `DISM /RestoreHealth`):

```cmd
DISM /Online /Cleanup-Image /RestoreHealth
sfc /scannow
```

> **Pro Tip:** If your Bluetooth adapter keeps disappearing after sleep even with its own Power Management option unchecked, open `devmgmt.msc`, expand **Universal Serial Bus controllers**, and uncheck **Allow the computer to turn off this device to save power** on each **USB Root Hub (USB 3.0)** and **Generic USB Hub**. Because internal Bluetooth radios attach via USB internally, Windows suspending the parent hub kills Bluetooth silently.

## Troubleshooting and Common Mistakes

| Mistake or Edge Case | Why It Fails | Correct Action |
| :--- | :--- | :--- |
| Checking only the Quick Settings icon | Windows hides the entire toggle when `bthserv` stops or the radio hangs | Run `Get-PnpDevice -Class Bluetooth` and inspect `services.msc` |
| Using `net stop bthserv && net start bthserv` | If `bthserv` is already stopped, `&&` aborts before `net start` runs | Run `net stop bthserv /y` and `net start bthserv` on separate lines |
| Clicking **Shut down** instead of **Restart** | Fast Startup writes the broken driver/kernel state to hibernation | Use **Restart** or run `shutdown /s /f /t 0` before a power drain |
| Deleting the driver while offline | Removing the vendor package with no installer leaves a dead or generic device | Download the OEM package first, then check *Attempt to remove the driver* |
| Skipping **Show hidden devices** | Disconnected or errored adapters remain invisible in `devmgmt.msc` | Enable **View > Show hidden devices** before assuming hardware failure |
| Restarting only `bthserv` for headsets | Audio endpoints also depend on `BTAGService` and pairing metadata | Restart both `bthserv` and `BTAGService`, then verify playback in `mmsys.cpl` |
| Pairing gear claimed by a phone | Single-point headphones silently reject new Windows connections | Disable Bluetooth on nearby phones and re-enter pairing mode |

## Frequently Asked Questions

### Why does Bluetooth reappear after a Restart but disappear after Shut down?

Windows 11 Fast Startup performs a hybrid shutdown that saves the kernel session and active driver states to disk, preserving a glitched Bluetooth power state across boots. A **Restart** forces a full kernel reload. Fix this permanently with updated OEM drivers or disable Fast Startup under **Control Panel** > **Power Options** > **Choose what the power buttons do** > **Change settings that are currently unavailable**.

### What should I do if Get-PnpDevice -Class Bluetooth returns nothing at all?

An empty result (or a `No MSFT_PnPDevice objects found` error) means Windows detects no Bluetooth hardware on the bus. Check **Universal Serial Bus controllers** in `devmgmt.msc` for *Unknown USB Device (Device Descriptor Request Failed)*, confirm Bluetooth is enabled in UEFI/BIOS, verify no airplane/wireless function key is active, and perform the 30-second EC power drain in Step 5. If it stays missing, the M.2 card may be unseated or defective.

### Which services in services.msc must be running for Windows 11 Bluetooth to work?

Four services coordinate Bluetooth: **Bluetooth Support Service** (`bthserv`) for core radio management, **Bluetooth Audio Gateway Service** (`BTAGService`) for hands-free headset profiles, **Device Association Service** (`DeviceAssociationService`) for pairing handshakes, and the per-user **Bluetooth User Support Service** (`BluetoothUserService_<suffix>`) for Quick Settings integration. The latter three default to `Manual (Trigger Start)` and can legitimately sit **Stopped** when idle, while setting `bthserv` to **Automatic** prevents post-sleep trigger failures.

### Can Windows Update break my Bluetooth driver, and how do I prevent it?

Yes. Windows Update occasionally replaces a stable Intel, Realtek, MediaTek, or Qualcomm driver with an older or generic build, causing Code 10 or Code 43 errors. Reinstall the OEM package or open `devmgmt.msc` > adapter **Properties** > **Driver** > **Roll Back Driver**. On Windows 11 Pro or Enterprise, you can block overwrites via `gpedit.msc` (**Computer Configuration** > **Administrative Templates** > **System** > **Device Installation** > **Device Installation Restrictions** > **Prevent installation of devices that match any of these device IDs**), remembering to disable the policy temporarily before manual upgrades.
