---
title: "Fix Wi-Fi Connected But No Internet in Windows 11"
slug: "windows-11-wifi-connected-no-internet-fix"
category: "windows-11"
description: "Fix Windows 11 'Connected, no internet' Wi-Fi errors fast using ipconfig, Winsock reset, custom DNS (1.1.1.1 / 8.8.8.8), and wireless adapter power fixes."
date: "2026-12-24"
reading_time: "5 min read"
keywords:
  - windows 11 wifi connected no internet fix
  - netsh winsock reset windows 11
  - flush dns windows 11
  - wifi keeps disconnecting windows 11
pin_highlights:
  - "Test phone on same Wi-Fi first to isolate PC vs. router/ISP"
  - "Run ipconfig /flushdns + release/renew in Admin Terminal"
  - "Reset Winsock & TCP/IP stack with netsh commands"
  - "Switch DNS to 1.1.1.1 (Cloudflare) or 8.8.8.8 (Google)"
  - "Disable 'Allow computer to turn off this device' on Wi-Fi adapter"
---

Seeing **Connected, no internet** (or the globe icon in the system tray) while your phone works fine on the same Wi-Fi usually points to a stale DHCP lease, corrupted Windows DNS/Winsock cache, stuck VPN adapter, or broken router DNS forwarding.

## Quick Diagnostic Table (Isolate the Cause in 30 Seconds)

| Quick Test | Result | What Is Broken |
| --- | --- | --- |
| Phone on same Wi-Fi | Also offline | Router or ISP outage — reboot modem/router for 30 seconds first. |
| `ping 1.1.1.1` succeeds, browser fails | IP works, names fail | Broken DNS server — switch DNS to `1.1.1.1` / `8.8.8.8`. |
| `ipconfig` shows `169.254.x.x` | APIPA self-assigned IP | Router DHCP lease failed — renew IP or restart router. |
| Works after disconnecting VPN | Stale kill-switch/TAP route | Disable VPN kill switch or reset network stack. |

## Step-by-Step Fix Guide

### Step 1: Flush DNS and Renew Your IP Lease

1. Right-click the Start button and select **Terminal (Admin)** or **Command Prompt (Admin)**.
2. Run these commands in order:

```cmd
ipconfig /release
ipconfig /flushdns
ipconfig /renew
```

3. Test connectivity right away by pinging Cloudflare DNS:

```cmd
ping 1.1.1.1 -n 4
```

### Step 2: Reset the Windows Winsock & TCP/IP Stack

If `ipconfig /renew` fails or browsers still say `DNS_PROBE_FINISHED_NO_INTERNET`, reset the Windows networking stack and reboot:

```cmd
netsh winsock reset
netsh int ip reset
```

Restart your PC immediately after running both commands so Windows applies the clean network stack.

### Step 3: Switch to Reliable Public DNS (Cloudflare or Google)

ISP DNS servers go down far more often than actual internet lines.

1. Open **Settings &rarr; Network & internet &rarr; Wi-Fi &rarr; Hardware properties**.
2. Next to **DNS server assignment**, click **Edit**, choose **Manual**, and toggle **IPv4** to **On**.
3. Enter:
   - **Preferred DNS**: `1.1.1.1` (Cloudflare) or `8.8.8.8` (Google)
   - **Alternate DNS**: `1.0.0.1` (Cloudflare) or `8.8.4.4` (Google)
   - **DNS over HTTPS**: Automatic (template)
4. Click **Save**.

### Step 4: Stop Windows from Sleeping Your Wi-Fi Card

If Wi-Fi drops to "No internet" after waking from sleep:

1. Press **Win + X** and open **Device Manager**.
2. Expand **Network adapters**, right-click your Wi-Fi card (e.g., Intel Wi-Fi 6E / Realtek / MediaTek), and select **Properties**.
3. Open the **Power Management** tab (if visible) and uncheck **Allow the computer to turn off this device to save power**.
4. Click **OK**.

### Step 5: Perform a Full Windows 11 Network Reset (Nuclear Clean Fix)

If nothing above restored access (especially after uninstalling a VPN or firewall):

1. Go to **Settings &rarr; Network & internet &rarr; Advanced network settings &rarr; Network reset**.
2. Click **Reset now** and confirm.
3. Wait for Windows to reinstall all network adapters and reboot automatically, then reconnect to your Wi-Fi with your password.

> **Quick Check:** Make sure no stray manual proxy is stuck on under **Settings &rarr; Network & internet &rarr; Proxy &rarr; Manual proxy setup** (set to **Off** unless required by your office network).

## Frequently Asked Questions

### Why does Windows say "No Internet" when websites actually load fine?
Windows checks connectivity by pinging Microsoft's NCSI probe endpoint (`msftconnecttest.com`). If a firewall, Pi-hole, or ad blocker blocks that domain, Windows displays the "No internet" globe icon even though normal browsing works.

### Will `netsh winsock reset` delete my saved Wi-Fi passwords?
No. Resetting Winsock and TCP/IP keeps saved Wi-Fi profiles intact. Only the full **Settings &rarr; Network reset** clears saved Wi-Fi networks and custom VPN adapters.

### Why did my Wi-Fi break right after disconnecting my VPN?
Many VPN clients enable a "Kill Switch" firewall rule or leave a virtual DNS server pointing at `10.x.x.x`. Re-open the VPN app, disable Kill Switch, disconnect cleanly, and run `ipconfig /flushdns`.

### Should I disable IPv6 to fix Windows 11 Wi-Fi issues?
Only as a temporary test if your router has a buggy IPv6 firmware implementation. In most cases, switching IPv4 DNS to `1.1.1.1` or updating your Wi-Fi driver fixes the issue cleanly without breaking modern IPv6 networks.
