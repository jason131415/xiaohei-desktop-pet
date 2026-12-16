<div align="center">

# Xiaohei Desktop Pet (小黑桌面宠物)

### A Lightweight, Browser-Free Windows Desktop Black Cat Driven by a 30 FPS Procedural 2D Rig

[简体中文](README.md) | **English**

[![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?logo=windows&logoColor=white)](start.bat)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](requirements.txt)
[![Dependency: Pillow](https://img.shields.io/badge/Runtime%20Deps-Pillow%20Only-10B981)](requirements.txt)
[![Tests: 24 Passing](https://img.shields.io/badge/Unit%20Tests-24%20Passing-22C55E)](tests/test_core.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Why Xiaohei](#why-xiaohei-desktop-pet) · [Highlights](#key-highlights) · [Showcase](#visual-showcase) · [Quick Start](#1-minute-quick-start) · [Interactions](#interactions--progression) · [AI Agent Bridge](#external-ai-agent-status-bridge) · [Architecture](#architecture--project-structure)

<br />

<img src="docs/images/hero-showcase.png" alt="Xiaohei Desktop Pet Showcase" width="96%" />

</div>

---

## Why Xiaohei Desktop Pet?

Most desktop pets either embed a heavy Electron/Chromium runtime consuming hundreds of megabytes of RAM, or loop stiff low-FPS GIFs that break on high-DPI monitors and interrupt your workflow.

**Xiaohei Desktop Pet** is built natively with **Python + tkinter + Win32 Layered Windows** and requires only **one runtime dependency (`Pillow`)**. Despite its tiny footprint, it delivers a **30 FPS procedural 2D rig, multi-window physics toys, circadian autonomous AI**, and a one-line CLI bridge that turns Xiaohei into a live **desktop status companion for your local AI agents**:

| Common Desktop Pet Pain Point | How Xiaohei Solves It |
|---|---|
| Heavy Electron/browser wrappers eating 300 MB+ RAM | **Zero web engine, ultra-lightweight**: Native Win32 layered transparent windows + `Pillow` only |
| Stiff sprite loops with inconsistent art/colors across poses | **30 FPS `CatRig` + unified charcoal-black palette**: Live breathing, eye tracking, 6-segment tail physics, 4-frame running gait, and calibrated fur colors across every pose |
| Either lifeless like a sticker or constantly distracting | **Autonomous life AI + circadian clock + DND**: Patrols, chases glowing butterflies, perches on active windows, or sleeps on its own—yet stays quiet during DND or Pomodoro focus |
| Toys pasted onto the pet window with no real desktop space | **True full-desktop transparent toy windows**: Spring-pendulum cat wand with tug-of-war, throwable yarn ball rallies, laser pinning, and 5-state mice with 200% DPI corner-hunt accuracy |
| Pure novelty disconnected from developer workflows | **External AI Agent Status Bridge (`pet_ctl.py`)**: Atomic CLI updates for agent status, speech bubbles, step labels, and bottom progress bars |

---

## 30 FPS Interaction & State Loop

```mermaid
flowchart LR
    A["Multi-Source Inputs<br/>Zoned Petting · Control Panel<br/>Circadian Autoplay AI · pet_ctl.py CLI"] --> B["Dual-Layer Behavior & Physics<br/>Main States / Micro-Actions / Affection<br/>Gravity · Toy Physics · Pomodoro"]
    B --> C["CatRig 30 FPS Compositor<br/>2D Rig · Eye Tracking · 4-Frame Gait<br/>Wardrobe · Particles · Bubbles & Progress"]
    C --> D["Native Win32 Presentation<br/>True-Alpha Layered Window · High DPI<br/>Throttled Audio · System Tray Icon"]
```

---

## Key Highlights

- **30 FPS Procedural 2D Rig & Unified Fur Palette**: Drives real-time breathing, cursor/toy pupil tracking, 4-stage natural blinking, flexible 6-segment tail swaying, 4-frame running cycles, and pendulum swinging when lifted by the scruff—with every pose color-calibrated to a consistent charcoal-black baseline.
- **Autonomous Life AI & Circadian Clock**: Choose between `Off`, `Normal`, and `Lively` autonomy. Xiaohei adapts behavior weights across morning, midday, and late-night hours—patrolling the desktop, chasing glowing butterflies, hopping into cardboard boxes, perching on your active window title bar, dancing, or fishing on its own.
- **Zoned Petting & Unlockable Wardrobe**: Petting the head triggers purring and hearts, poking the belly makes Xiaohei kick back, and touching the tail earns airplane ears. Build affection across 6 tiers to unlock **5 wearables**, plus automatic gold-rimmed focus glasses during Pomodoro sessions.
- **4 Physics Toys, 6 Mischief Modes & 3 Snacks**:
  - **Toys**: Spring-pendulum cat wand (stalking, jumping, tug-of-war, feather bursts), 4-color throwable yarn ball (full-screen rallies & tangle easter egg), jitter-tracked laser pointer (0.5s pin & dart), and 5-state expressive mouse (cursor herding, speech quips, trophy carrying, auto-respawn).
  - **Fun & Mischief**: 4-frame disco dancing with beat audio, desktop fishing (catch dried fish, rare golden koi, mystery slipper, or empty can), cardboard box ambush, screen-edge peeking, 60ms foreground window perching, and playful cursor nudges.
  - **Snacks**: Dried Fish (`+5` affection + fading fishbone), Creamy Treat (`+7` affection + hearts), and Catnip (`+6` affection + 15s rainbow sparkle zoomies).
- **Standalone Control Panel, Native Tray & Pomodoro**: Card-based native tkinter settings window for stats, quick play, Pomodoro presets (`15/25/45m` focus & `5/10m` break), wardrobe, live scale (`0.8x / 1.0x / 1.25x`), and Windows autostart, backed by a zero-dependency Win32 system tray icon.
- **External AI Agent Status Bridge**: Drive Xiaohei from any local CLI, hook, or AI agent via [`pet_ctl.py`](pet_ctl.py) across 7 states (`idle`, `thinking`, `running`, `waiting`, `done`, `failed`, `sleeping`) with step labels and progress bars.

---

## Visual Showcase

### 1. Unified Multi-Pose Sprites & Affection Wardrobe
Every pose and accessory below is rendered directly by the built-in `CatRig` and `Renderer` true-alpha compositor.

<img src="docs/images/poses-and-wardrobe.png" alt="Xiaohei Multi-Pose & Wardrobe Gallery" width="96%" />

### 2. Physics Toys, Snacks & External AI Agent Status Bridge
Left: full-desktop physics toys, tangle/trophy easter eggs, and snacks. Right: live AI agent task bubbles and progress strips driven by `pet_ctl.py`.

<img src="docs/images/toys-and-agent-bridge.png" alt="Physics Toys and External AI Agent Status Bridge" width="96%" />

---

## 1-Minute Quick Start

### Prerequisites
- **OS**: Windows 10 / 11 (High-DPI aware)
- **Python**: Python 3.10+ (tested up to Python 3.14)

### Option 1: Run from Source

```powershell
git clone https://github.com/jason131415/xiaohei-desktop-pet.git
cd xiaohei-desktop-pet

python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

python pet.py
```

Once `.venv` is ready, you can also double-click [`start.bat`](start.bat) to launch silently without a console window.

### Option 2: Build Standalone `.exe`

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
```

| Mode | Script | Output | Best For |
|---|---|---|---|
| **Folder Build (Recommended)** | [`build.bat`](build.bat) | `dist\XiaoheiPet\XiaoheiPet.exe` | Instant startup for daily use or zip distribution |
| **Single-File Build** | [`build_onefile.bat`](build_onefile.bat) | `dist\XiaoheiPet.exe` | Sharing a single portable executable |

---

## Interactions & Progression

- **Zoned Petting**: Head = purring & hearts; belly = playful kick; tail = annoyed warning; rapid clicks trigger combo squish effects.
- **Drag & Shake**: Lift by the scruff for pendulum physics and gravity landing; vigorous shaking triggers the spinning-stars dizzy easter egg.
- **Wardrobe Unlocks**:
  - 🎀 Bowtie (`0` affection) · 🧣 Warm Scarf (`10`) · 🕶 Sunglasses (`30`) · 👒 Straw Hat (`60`) · 🎅 Santa Hat (`100`) · 👓 Focus Glasses (auto-equipped during Pomodoro focus).

---

## External AI Agent Status Bridge

Connect Claude Code hooks, Codex, WorkBuddy, or any local automation script via [`pet_ctl.py`](pet_ctl.py):

```powershell
# Report active task, current sub-step, and progress bar
python pet_ctl.py set running "Building technical proposal" --step "Rendering 5-layer diagram" --progress 4/6

# Update lifecycle states
python pet_ctl.py set thinking "Analyzing requirements..."
python pet_ctl.py set waiting "Waiting for user review"
python pet_ctl.py set done "All tasks completed!" --progress 6/6
python pet_ctl.py set failed "Unit tests failed"

# Inspect or reset status / toggle preferences
python pet_ctl.py get
python pet_ctl.py reset
python pet_ctl.py prefs dnd true
```

### Built-In Antigravity Hook & Multi-App Support

- **Antigravity (Automatic Lifecycle Hooks)**: Merge [`hooks/antigravity_hooks.example.json`](hooks/antigravity_hooks.example.json) into `~/.gemini/config/hooks.json` pointing to [`hooks/antigravity_pet_hook.py`](hooks/antigravity_pet_hook.py). Every turn start (`PreInvocation`), tool call (`PreToolUse`), question prompt, and completion/error (`Stop`) automatically updates Xiaohei's bubble, step label, and chime.
- **WorkBuddy / Claude Code / Codex**: Call `pet_ctl.py set ...` from skills or hooks for fine-grained step & progress reporting.
- **Closed Desktop Clients (e.g., Doubao)**: `SessionMonitor` watches comma-separated process prefixes (`WorkBuddy,Antigravity,Doubao` by default) to auto-wake Xiaohei when you're active.

### Optional Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `XIAOHEI_PET_DIR` | `%USERPROFILE%\.workbuddy\pet` | Runtime state directory (`status.json`, `prefs.json`, `position.json`, `stats.json`, `pet.log`) |
| `XIAOHEI_MONITOR_EXE` | `WorkBuddy,Antigravity,Doubao` | Comma-separated process name prefixes (case-insensitive) for multi-app activity detection |

---

## Architecture & Project Structure

```text
xiaohei-desktop-pet/
├── pet.py                      # Entry point (DPI awareness + single-instance mutex + PetApp)
├── pet_ctl.py                  # External AI Agent status bridge CLI
├── requirements.txt            # Runtime dependency (Pillow only)
├── start.bat                   # Silent Windows launcher (prefers local .venv)
├── build.bat / build_onefile.bat  # PyInstaller folder / single-file build scripts
├── gen_frames_from_sit.py      # Sprite frame generator from base sitting pose
├── gen_rig_parts.py            # 2D rig layer splitter into assets/rig/
├── normalize_cat_colors.py     # Cross-pose fur color calibration tool
├── soundsynth.py               # Procedural generator for 12 wav sound effects
├── xiaohei/                    # Core application package (11 modules)
│   ├── app.py                  # PetApp 30 FPS main loop, interactions & autoplay AI
│   ├── behavior.py             # Dual-layer state machine, idle tiers & affection
│   ├── rig.py                  # CatRig 2D layered rig, gait, dance & fishing engine
│   ├── renderer.py             # True-alpha compositor, wardrobe, particles & status strip
│   ├── toys.py                 # Standalone layered toy windows, butterfly & paw prints
│   ├── settings_ui.py          # Native tkinter card-based control panel
│   ├── win32_platform.py       # High-DPI, Win32 layered rendering, tray & autostart
│   ├── storage.py              # Atomic persistence for prefs, status, position & stats
│   ├── audio.py                # Priority & cooldown-throttled audio manager
│   ├── logging_util.py         # File logging and uncaught exception hook
│   └── config.py               # Global constants, circadian weights & dialogue lines
├── hooks/                      # Antigravity lifecycle hook script & hooks.json template
├── tests/
│   └── test_core.py            # 24 regression tests (rig, color uniformity, bridge, v6–v17)
├── assets/                     # Icon, frames, 2D rig layers & 12 wav sound effects
└── docs/images/                # README showcase images
```

---

## Development & Testing

Install `numpy` in your dev venv if you want to run the full color-uniformity regression suite:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Roadmap

- [x] 30 FPS procedural 2D rig, unified charcoal-black palette, and 4-frame running gait
- [x] Full-desktop physics toys (wand, yarn ball, laser, 5-state mouse) & 3 snacks
- [x] Zoned petting, 5 unlockable wearables, disco dancing, desktop fishing & circadian autoplay AI
- [x] Native control panel, Win32 system tray, Pomodoro focus timer & `pet_ctl.py` agent bridge
- [x] Plug-and-play Antigravity lifecycle hook (`hooks/antigravity_pet_hook.py`)
- [ ] Additional cat coat themes (calico, orange tabby, ragdoll)
- [ ] Automated GitHub Releases builds

---

## Contributing & License

Issues and Pull Requests are warmly welcomed! Please run `python -m unittest discover -s tests -v` before submitting changes.

If Xiaohei brings a smile to your desktop, consider giving this repo a **Star**!

Licensed under the [MIT License](LICENSE).
