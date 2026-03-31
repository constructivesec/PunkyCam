# PunkyCam

Capture any screen region and broadcast it as a virtual webcam — so any app (Chrome, SpellTable, Zoom, Discord, etc.) can use it as a camera input.

---

## Quick Start

1. Run `setup.bat` to create the virtual environment and install dependencies.
2. Install the **OBS Virtual Camera driver** (see below).
3. Run PunkyCam:
   ```
   venv\Scripts\python.exe main.py
   ```
4. Draw a selection rectangle over the area you want to capture.
5. Click **Start Capture**.
6. In Chrome/your app, select **"OBS Virtual Camera"** as the camera source.

---

## Installing the Virtual Camera Driver

PunkyCam streams to a virtual webcam device. This requires a driver to be installed once.

### Option A: OBS Studio (Recommended)

1. Download **OBS Studio** from [https://obsproject.com](https://obsproject.com)
2. Run the installer (full install, not portable)
3. Open OBS Studio once — this registers the virtual camera driver
4. You can close OBS after that; the driver persists

The virtual camera will show up as **"OBS Virtual Camera"** in any app's camera list.

### Option B: Standalone OBS-VirtualCam Plugin

For users who do not want to install full OBS, a standalone plugin is available:  
[https://github.com/Fenrirthviti/obs-virtual-cam/releases](https://github.com/Fenrirthviti/obs-virtual-cam/releases)

---

## Selecting PunkyCam in Chrome / SpellTable

1. Open SpellTable (or any other browser-based app) in Chrome.
2. When prompted for camera access, click **Allow**.
3. Open Chrome's camera settings: `chrome://settings/content/camera`
4. From the dropdown, select **OBS Virtual Camera**.
5. Refresh the SpellTable page — it will now use your screen region as the camera.

**SpellTable-specific tip:**  
Capture just your game board area (drag the selection over the physical playing surface on your screen). Keep it 16:9 for best results.

---

## Using the Blank Feature

The **Blank** button (also available in the tray menu and via hotkey) lets you instantly hide your screen from the camera without stopping the stream.

- **LIVE** (green button): your captured region is being streamed.
- **BLANKED** (amber button): a configured placeholder is sent instead — solid black by default.

### Global Hotkey

Default: **Ctrl+Shift+B**  
Toggles blank from any application, without having to switch focus to PunkyCam.

To change the hotkey: open **Settings** → **Blank Hotkey**.

### Blank Frame Styles

Configure via **Settings**:

| Style | Description |
|-------|-------------|
| Solid color | Plain colored frame (default: black) |
| Static image | A PNG/JPG you choose (e.g., a "Be Right Back" graphic) |
| Text overlay | Renders text centered on the blank color background |

---

## System Tray

After the region is selected, PunkyCam minimizes to the system tray.  
Right-click the tray icon for quick access:

| Option | Action |
|--------|--------|
| Show Window | Open the control panel |
| Reselect Region | Draw a new capture region |
| Blank / Unblank | Toggle blank mode |
| Start / Stop Capture | Toggle streaming |
| Settings | Open settings window |
| Exit | Quit PunkyCam |

**Tray icon colors:**
- 🟢 Green — streaming live
- 🟡 Yellow — blanked (streaming placeholder)
- 🔴 Red — stopped

---

## Settings

| Setting | Options | Default |
|---------|---------|---------|
| Target FPS | 15 / 30 / 60 | 30 |
| Output scale | 50% / 75% / 100% | 100% |
| Blank style | Color / Image / Text | Color |
| Blank color | Color picker | Black |
| Blank image | File path | — |
| Blank text | Free text | "Be Right Back" |
| Hotkey | Key combo | ctrl+shift+b |
| Auto-start on launch | Toggle | Off |

Config is saved to: `%USERPROFILE%\.punkycam\config.json`

---

## Building a Standalone .exe

```bat
setup.bat        # install deps (once)
build.bat        # produces dist\punkycam.exe
```

The `.exe` is fully self-contained — no Python required on the target machine.  
The OBS Virtual Camera driver must still be installed separately (by design).

---

## Logs

Errors are logged to: `%USERPROFILE%\.punkycam\punkycam.log`

---

## Troubleshooting

**"No virtual camera driver detected"**  
→ Install OBS Studio and run it once. See [Installing the Virtual Camera Driver](#installing-the-virtual-camera-driver).

**Camera not appearing in Chrome**  
→ Make sure OBS Virtual Camera is selected in `chrome://settings/content/camera`, then refresh the page.

**High CPU usage**  
→ Lower the FPS in Settings (15 FPS is usually sufficient for card games). Also try reducing the Output Scale to 75% or 50%.

**Black frames even when not blanked**  
→ Ensure PunkyCam has permission to capture the screen (Windows 11 may require screen capture permissions in Privacy settings).

**Region goes off-screen after monitor change**  
→ PunkyCam will prompt you to reselect. Alternatively, delete `%USERPROFILE%\.punkycam\config.json` to reset.

---

## Dependencies

- [pyvirtualcam](https://github.com/letmaik/pyvirtualcam) — virtual camera output
- [dxcam](https://github.com/ra1nty/DXcam) — fast DirectX screen capture (optional)
- [mss](https://python-mss.readthedocs.io/) — cross-platform screen capture (fallback)
- [Pillow](https://python-pillow.org/) — image processing
- [pystray](https://github.com/moses-palmer/pystray) — system tray
- [keyboard](https://github.com/boppreh/keyboard) — global hotkeys
- [PyInstaller](https://pyinstaller.org/) — packaging
