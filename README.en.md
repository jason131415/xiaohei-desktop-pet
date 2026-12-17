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
| Either lifeless like a sticker or constantly distracting | **Autonomous life AI + fullscreen auto-hide + boss key**: Adapts across day/night, auto-hides for fullscreen games/videos, and toggles instantly with `Ctrl+Alt+H` |
| Toys pasted onto the pet window with no real desktop space | **True full-desktop transparent toy windows**: Spring-pendulum cat wand with tug-of-war, throwable yarn ball rallies, laser pinning, and 5-state mice with 200% DPI corner-hunt accuracy |
| Pure novelty disconnected from developer workflows | **Multi-Source AI Agent Ecosystem (CLI / Hooks / MCP)**: Concurrent agent registry, state-colored clickable bubbles, notification inbox, Antigravity & Claude Code hooks, and built-in stdio MCP server |

---

## 30 FPS Interaction & State Loop

```mermaid
flowchart LR
    A["Multi-Source Inputs<br/>Zoned Petting · Global Hotkeys<br/>Circadian AI · CLI / Hooks / MCP"] --> B["Behavior, Achievements & Agent Pool<br/>Main States / Achievements & Codex<br/>Multi-Source Arbitration · Physics · Pomodoro"]
    B --> C["CatRig 30 FPS Compositor<br/>2D Rig · Eye Tracking · 4-Frame Gait<br/>Wardrobe · State-Colored Clickable Bubbles"]
    C --> D["Native Win32 Presentation<br/>True-Alpha Layered Window · Fullscreen Auto-Hide<br/>Throttled Audio · Tray & Event Inbox"]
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
- **3-Tab Control Panel, Global Hotkeys & Fullscreen Auto-Hide**: Native tkinter panel organized into **Control & Settings**, **Agent Feed**, and **Achievements & Codex** tabs—tracking **10 achievements** (`+5` affection each) and **4 fishing codex catches**, with zero-dependency Win32 global hotkeys (`Ctrl+Alt+H` boss key, `Ctrl+Alt+D` DND, `Ctrl+Alt+P` Pomodoro) and automatic fullscreen app avoidance.
- **Multi-Source AI Agent Ecosystem (CLI + Hooks + MCP)**: Powered by [`agent_bridge.py`](xiaohei/agent_bridge.py) with concurrent multi-source status arbitration (`waiting > failed > running > thinking > done > idle`), a 25-event notification inbox, state-colored source-badged bubbles (`AG`/`CC`/`CLI`/`MCP`), 5 clickable action types (`open` / `focus` / `copy` / `code` / `rerun`), plug-and-play **Antigravity & Claude Code hooks**, and a zero-dependency stdio **MCP Server** ([`pet_mcp.py`](pet_mcp.py)).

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
- **Global Hotkeys & Fullscreen Auto-Hide**: `Ctrl+Alt+H` toggles boss-key hide/show, `Ctrl+Alt+D` toggles DND, and `Ctrl+Alt+P` starts/pauses Pomodoro; Xiaohei automatically hides when a fullscreen game or video is active.
- **Achievements & Fishing Codex**: Unlock **10 milestone badges** (`+5` affection each) and collect all **4 fishing catches** (Dried Fish, Rare Golden Koi, Mystery Slipper, Empty Can) in the control panel.
- **Wardrobe Unlocks**:
  - 🎀 Bowtie (`0` affection) · 🧣 Warm Scarf (`10`) · 🕶 Sunglasses (`30`) · 👒 Straw Hat (`60`) · 🎅 Santa Hat (`100`) · 👓 Focus Glasses (auto-equipped during Pomodoro focus).

---

## External AI Agent Status Bridge

Xiaohei ships with a multi-source agent status registry ([`xiaohei/agent_bridge.py`](xiaohei/agent_bridge.py)), CLI bridge ([`pet_ctl.py`](pet_ctl.py)), and zero-dependency **MCP Server** ([`pet_mcp.py`](pet_mcp.py)). Concurrent agents and CLI builds report independently without overwriting each other, prioritized by `waiting > failed > running > thinking > done > idle` with an automatic 25-item notification inbox (`events.json`):

```powershell
# Multi-source updates with clickable bubble actions (open / focus / copy / code / rerun)
python pet_ctl.py set running "Building technical proposal" --source workbuddy --step "Rendering diagram" --progress 4/6
python pet_ctl.py set waiting "Waiting for approval" --source antigravity --focus Antigravity --action-label "Focus"
python pet_ctl.py set failed "Test failed" --source cli --code "xiaohei/app.py:88" --action-label "Jump to line"
python pet_ctl.py set failed "Build failed" --source cli --rerun "pytest -q" --action-label "Rerun"

# Wrap any CLI build/test command (live elapsed timer + automatic failure log link)
python pet_ctl.py run --title "Run unit tests" -- .\.venv\Scripts\python.exe -m unittest discover -s tests

# Inspect snapshot, view event inbox, install Claude Code hooks, or reset a source
python pet_ctl.py get
python pet_ctl.py events --limit 10
python pet_ctl.py install-hooks
python pet_ctl.py reset --source cli
python pet_ctl.py prefs auto_hide_fullscreen true
```

> Bubbles are color-coded by state (amber for `waiting`, coral red for `failed`, emerald for `done`, blue for clickable), show top-left source pills (`AG` / `CC` / `WB` / `CLI` / `MCP`), and display a clickable multi-task counter on the bottom strip to cycle between active agents.

### Built-In Hooks, MCP Server & Multi-App Support

- **Antigravity (Automatic Lifecycle Hooks)**: Merge [`hooks/antigravity_hooks.example.json`](hooks/antigravity_hooks.example.json) into `~/.gemini/config/hooks.json` pointing to [`hooks/antigravity_pet_hook.py`](hooks/antigravity_pet_hook.py) for automatic `AG` updates with clickable `focus`/`copy` actions.
- **Claude Code (One-Click Hook Installer)**: Run `python pet_ctl.py install-hooks` to idempotently merge [`hooks/claude_code_pet_hook.py`](hooks/claude_code_pet_hook.py) into `~/.claude/settings.json` for `CC` prompt, tool, notification, and stop events.
- **Any MCP Client (Built-In stdio MCP Server)**: Point Claude Desktop, Cursor, Antigravity, or Windsurf to `python pet_mcp.py` to expose `pet_set_status`, `pet_notify`, `pet_clear_source`, and `pet_get_events`.
- **Closed Desktop Clients (e.g., Doubao)**: `SessionMonitor` watches comma-separated process prefixes (`WorkBuddy,Antigravity,Doubao` by default) to auto-wake Xiaohei when you're active.

### Optional Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `XIAOHEI_PET_DIR` | `%USERPROFILE%\.workbuddy\pet` | Runtime state directory (`status.json`, `events.json`, `prefs.json`, `position.json`, `stats.json`, `pet.log`) |
| `XIAOHEI_MONITOR_EXE` | `WorkBuddy,Antigravity,Doubao` | Comma-separated process name prefixes (case-insensitive) for multi-app activity detection |
| `XIAOHEI_CLAUDE_WINDOW` | `Claude` | Window title keyword used by Claude Code hook `focus` actions |

---

## Architecture & Project Structure

```text
xiaohei-desktop-pet/
├── pet.py                      # Entry point (DPI awareness + single-instance mutex + PetApp)
├── pet_ctl.py                  # External AI Agent status bridge CLI (set / run / events / install-hooks)
├── pet_mcp.py                  # Zero-dependency JSON-RPC 2.0 stdio MCP Server
├── requirements.txt            # Runtime dependency (Pillow only)
├── start.bat                   # Silent Windows launcher (prefers local .venv)
├── build.bat / build_onefile.bat  # PyInstaller folder / single-file build scripts
├── gen_frames_from_sit.py      # Sprite frame generator from base sitting pose
├── gen_rig_parts.py            # 2D rig layer splitter into assets/rig/
├── normalize_cat_colors.py     # Cross-pose fur color calibration tool
├── soundsynth.py               # Procedural generator for 12 wav sound effects
├── xiaohei/                    # Core application package (13 modules)
│   ├── app.py                  # PetApp 30 FPS main loop, interactions & autoplay AI
│   ├── agent_bridge.py         # Multi-source agent pool, priority arbitration & event inbox
│   ├── achievements.py         # 10 milestone achievements & 4-item fishing codex
│   ├── behavior.py             # Dual-layer state machine, idle tiers & affection
│   ├── rig.py                  # CatRig 2D layered rig, gait, dance & fishing engine
│   ├── renderer.py             # True-alpha compositor, state-colored clickable bubbles & strip
│   ├── toys.py                 # Standalone layered toy windows, butterfly & paw prints
│   ├── settings_ui.py          # Native tkinter 3-tab control panel (Settings / Agents / Codex)
│   ├── win32_platform.py       # High-DPI, layered rendering, tray, hotkeys & fullscreen detection
│   ├── storage.py              # Atomic persistence for prefs, status, position & stats
│   ├── audio.py                # Priority & cooldown-throttled audio manager
│   ├── logging_util.py         # File logging and uncaught exception hook
│   └── config.py               # Global constants, circadian weights & dialogue lines
├── hooks/                      # Antigravity & Claude Code lifecycle hooks + config templates
├── tests/
│   └── test_core.py            # 28 regression tests (rig, color uniformity, hotkeys, codex & Agent v2)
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
- [x] 3-tab control panel, Win32 system tray, global hotkeys (boss key/DND/Pomodoro) & fullscreen auto-hide
- [x] 10 milestone achievements & 4-item fishing codex
- [x] Multi-source agent pool, clickable state-colored bubbles (5 actions), event inbox, Antigravity & Claude Code hooks, and stdio MCP Server (`pet_mcp.py`)
- [ ] Additional cat coat themes (calico, orange tabby, ragdoll)
- [ ] Automated GitHub Releases builds

---

## Contributing & License

Issues and Pull Requests are warmly welcomed! Please run `python -m unittest discover -s tests -v` before submitting changes.

If Xiaohei brings a smile to your desktop, consider giving this repo a **Star**!

Licensed under the [MIT License](LICENSE).
