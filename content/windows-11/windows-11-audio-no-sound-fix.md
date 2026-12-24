---
title: "Fix No Sound or Audio Not Working in Windows 11"
slug: "windows-11-audio-no-sound-fix"
category: "windows-11"
description: "Fix silent speakers, dead headphones, and crackling audio in Windows 11 by verifying output devices, restarting Windows Audio services, disabling enhancements, and resetting drivers."
date: "2026-12-24"
reading_time: "5 min read"
keywords:
  - windows 11 no sound fix
  - windows 11 audio not working headphones
  - restart windows audio service
  - audio enhancements windows 11 off
pin_highlights:
  - "Check Quick Settings (Win + A) -> Audio Output device first"
  - "Restart Audiosrv & AudioEndpointBuilder via Admin PowerShell"
  - "Turn OFF Audio Enhancements & Spatial Sound to fix silent/crackling sound"
  - "Reset sample rate to 24-bit, 48000 Hz (Studio Quality)"
  - "Reinstall Realtek / USB / HDMI audio driver cleanly in Device Manager"
---

Silent speakers, missing headphones, or audio disappearing after a Windows 11 update or monitor switch almost always comes down to a swapped default output (like an HDMI monitor stealing sound), a stalled Windows Audio service, or broken audio enhancement filters.

## Quick Audio Symptom-to-Fix Table

| Symptom | Common Culprit | Instant Fix |
| --- | --- | --- |
| Zero sound everywhere after plugging in monitor | GPU HDMI/DisplayPort audio hijacked default output | Press **Win + A** &rarr; click sound output arrow &rarr; pick Speakers/Headphones. |
| Sound works in Chrome, silent in one app/game | Per-app Volume Mixer muted or routed to wrong device | Open **Settings &rarr; System &rarr; Sound &rarr; Volume mixer** &rarr; click **Reset**. |
| Red X on speaker icon ("No audio output device") | Stopped `Audiosrv` or broken Realtek/Intel SST driver | Restart audio services & reinstall audio controller in Device Manager. |
| Crackling, robotic, or dead sound after update | Corrupted Audio Enhancements or Exclusive Mode lock | Disable **Audio enhancements** and set format to `24-bit, 48000 Hz`. |
| Bluetooth headphones connected but silent | Connected to "Hands-Free AG Audio" instead of Stereo | Switch output to **Headphones (Stereo)** and check input microphone assignment. |

## Step-by-Step Windows 11 Audio Fix

### Step 1: Verify Output Device & Reset Volume Mixer

1. Press **Win + A** to open Quick Settings, click the **output selector icon** next to the volume slider, and choose your actual speakers or headset.
2. Open **Settings &rarr; System &rarr; Sound &rarr; Volume mixer**.
3. Confirm **System sounds** and your app aren't muted, or click **Reset sound devices and volumes for all apps to the recommended defaults**.

### Step 2: Restart Windows Audio Services via PowerShell

When the Windows audio engine crashes silently, restarting both core services brings sound back immediately without rebooting:

1. Right-click Start &rarr; **Terminal (Admin)**.
2. Run:

```powershell
Restart-Service -Name "AudioEndpointBuilder" -Force
Restart-Service -Name "Audiosrv" -Force
```

3. Play a test sound under **Settings &rarr; System &rarr; Sound &rarr; [Your Device] &rarr; Test**.

### Step 3: Disable Audio Enhancements & Fix Sample Rate

Broken vendor DSP effects (Dolby, DTS, Nahimic, Realtek enhancements) frequently mute Windows 11 output after cumulative updates.

1. Go to **Settings &rarr; System &rarr; Sound** and click your active output device.
2. Set **Audio enhancements** to **Off**.
3. Set **Spatial audio** to **Off**.
4. Under **Format**, choose **24 bit, 48000 Hz (Studio Quality)** and click **Test**.

### Step 4: Turn Off Exclusive Mode Lock

If sound dies whenever you open Zoom, Discord, or a DAW:

1. Press **Win + R**, type `mmsys.cpl`, and press **Enter** to open the classic Sound panel.
2. Double-click your playback device &rarr; open the **Advanced** tab.
3. Uncheck **Allow applications to take exclusive control of this device**.
4. Click **Apply &rarr; OK**.

### Step 5: Reinstall the Audio Driver Cleanly

1. Press **Win + X** &rarr; **Device Manager**.
2. Expand **Sound, video and game controllers**.
3. Right-click your audio device (e.g., **Realtek(R) Audio** or **USB Audio Device**) &rarr; **Uninstall device** (leave "Attempt to remove the driver" *unchecked* first so Windows reloads its verified inbox driver cleanly).
4. **Restart your PC** — Windows 11 automatically reinstalls the audio stack on boot.

> **Laptop Tip (Intel 11th–14th Gen):** If your built-in speakers completely vanished with a yellow triangle next to **Intel Smart Sound Technology (Intel SST)** under System Devices, install the latest chipset + audio driver pack directly from your laptop manufacturer's support page.

## Frequently Asked Questions

### Why did my sound disappear after updating NVIDIA or AMD graphics drivers?
GPU installers include an HDMI/DisplayPort audio driver and often switch Windows' default playback device to your monitor — even if your monitor has no built-in speakers. Press **Win + A** and switch the output back to your speakers or headphones.

### Why do my Bluetooth headphones sound terrible when I join a Discord or Teams call?
Bluetooth cannot simultaneously run high-bitrate stereo output and a microphone input over classic HFP profiles, so Windows switches the headset into low-bandwidth mono "Hands-Free" mode. Set your **Input** device to a separate desk/laptop mic so your headphones stay in crisp Stereo mode.

### What if the Windows Audio service refuses to start with Error 0x80070005 (Access Denied)?
Open **Services** (`services.msc`), double-click **Windows Audio**, open the **Log On** tab, ensure **Local Service** is selected (or re-enter blank password), click **Apply**, and run `sfc /scannow` in an Administrator terminal.

### How can I quickly test whether the problem is Windows or my headphones?
Plug the headphones into a smartphone or test a different pair of USB/3.5mm headphones on your PC. If the green volume bar bounces in `mmsys.cpl` while you hear nothing, the issue is the physical jack, cable mute switch, or speaker volume knob.
