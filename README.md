<div align="center">

# 小黑桌面宠物 (Xiaohei Desktop Pet)

### 零浏览器内核、30 FPS 程序化 2D 骨骼驱动的轻量 Windows 互动小黑猫

**简体中文** | [English](README.en.md)

[![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?logo=windows&logoColor=white)](start.bat)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](requirements.txt)
[![Dependency: Pillow](https://img.shields.io/badge/Runtime%20Deps-Pillow%20Only-10B981)](requirements.txt)
[![Tests: 24 Passing](https://img.shields.io/badge/Unit%20Tests-24%20Passing-22C55E)](tests/test_core.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[为什么做小黑](#为什么做小黑桌面宠物) · [核心亮点](#核心亮点) · [实景图鉴](#实景与图鉴展示) · [1 分钟上手](#1-分钟快速上手) · [玩法速查](#互动玩法与成长体系) · [AI Agent 桥接](#外部-ai-agent-状态桥接) · [系统架构](#系统架构与目录结构)

<br />

<img src="docs/images/hero-showcase.png" alt="小黑桌面宠物全景展示" width="96%" />

</div>

---

## 为什么做小黑桌面宠物？

很多桌面宠物要么基于 Electron / 浏览器内核动辄吃掉数百 MB 内存，要么只是生硬循环几张低帧率 GIF、互动单一，或者在高分屏（150%/200% DPI）下错位闪烁、干活时乱弹挡鼠标。

**小黑桌面宠物（Xiaohei Desktop Pet）** 用纯原生 **Python + tkinter + Win32 分层窗口（Layered Window）** 打造，运行时仅依赖一个 `Pillow` 库，却塞进了完整的 **30 FPS 程序化 2D 骨骼引擎、物理玩具系统、自主生活 AI 生物钟**，还能通过一行 CLI 变成你本地 **AI Agent 的桌面状态播报员**：

| 传统桌宠常见痛点 | 小黑桌面宠物的工程化方案 |
|---|---|
| 套壳浏览器 / Electron，后台常驻内存动辄 300 MB+ | **零 Web 内核、纯原生轻量**：仅依赖 `Pillow` 与 Windows 原生分层窗口，启动快、资源占用极低 |
| 几张静态帧硬切，动作僵硬、不同姿态画风和毛色割裂 | **30 FPS `CatRig` 分层骨骼 + 全姿态毛色统一**：实时呼吸、瞳孔追踪、6 段柔韧摇尾、4 帧真实奔跑与全精灵炭黑基准校准 |
| 放桌面要么一动不动像贴纸，要么频繁弹窗打扰工作 | **自主生活 AI + 全屏自动避让 + 全局老板键**：按早/午/夜 3 时段自主活动；看视频/打游戏全屏自动隐藏，`Ctrl+Alt+H` 一键藏猫 |
| 玩具和特效只是“贴在猫身上”，缺少真实的桌面物理互动 | **全桌面独立透明玩具窗口**：逗猫棒弹簧绳摆拔河、毛线球满屏抛扔回传、活体 5 态戏精老鼠与 200% 高 DPI 精准追捕 |
| 只会卖萌，无法融入开发者 / AI 用户的日常工作流 | **多源 AI Agent 联动生态（CLI / Hooks / MCP）**：支持多 Agent 并行状态池、可点击跳转气泡、事件收件箱与 Antigravity / Claude Code / MCP 开箱即用 |

---

## 30 FPS 互动与状态驱动闭环

```mermaid
flowchart LR
    A["多源输入驱动<br/>鼠标分部位互动 · 全局快捷键<br/>生物钟 AI · CLI / Hooks / MCP"] --> B["双层行为、成就与 Agent 仲裁<br/>主行为 / 微动作 / 成就与图鉴<br/>多源优先级池 · 玩具物理 · 番茄钟"]
    B --> C["CatRig 30 FPS 合成引擎<br/>分层骨骼 · 瞳孔追踪 · 4帧步态<br/>头饰换装 · 状态色可点击气泡 · 底带"]
    C --> D["原生 Win32 呈现与反馈<br/>真 Alpha 分层透明窗口 · 全屏自动避让<br/>节流优先级音效 · 系统托盘与收件箱"]
```

---

## 核心亮点

- **30 FPS 程序化 2D 分层骨骼与毛色统一**：基于 `assets/rig/` 实时驱动胸腹呼吸起伏、眼眶内动态瞳孔追踪、4 阶段自然眨眼、6 段柔韧波浪尾、4 帧真实四脚奔跑与悬空拎起钟摆惯性；全套姿态精灵统一校准至炭黑色基准，保留金色眼瞳、粉色肉垫与白色胸毛。
- **自主生活 AI 与生物钟**：支持 `关闭` / `适中` / `精力旺盛` 三档活跃度，按早晨、午间、深夜时段自动切换生活权重——自己巡逻领地、发现并追捕发光小蝴蝶、钻纸箱、爬上前景窗口顶边栖息，甚至自娱自乐蹦迪或钓鱼；支持 5 级渐进空闲自动趴睡，鼠标静止 45 秒还会靠着光标打盹。
- **分部位撸猫与好感度换装体系**：摸头呼噜冒爱心、戳肚子踢脚抗议、扯尾巴飞机耳警告；连点触发解压连击，拎起来猛晃会头晕冒金星；随好感度提升逐步解锁 **5 款头饰配饰**，番茄钟专注期间自动佩戴金边圆框小眼镜。
- **4 大物理玩具 + 6 大整活玩法 + 3 款零食**：
  - **玩具**：弹簧绳摆逗猫棒（盯梢/高空诱跳/咬住拔河/爆羽毛）、四色全桌面抛扔毛线球（回传连击/缠线彩蛋）、跟手微颤激光笔（按住红点 0.5 秒窜逃）、5 态活体戏精老鼠（光标驱赶/墙角投降/叼鼠献礼/自动续放）。
  - **整活**：4 帧猫猫迪斯科跳舞、桌面持竿垂钓（可钓小鱼干 / 稀有金锦鲤 / 神秘破拖鞋 / 空易拉罐）、快递纸箱探尾埋伏、屏幕边缘偷看、60ms 跟手窗口栖息、轻推光标与趣味假通知。
  - **零食**：小鱼干（吃完留渐隐鱼骨）、猫条（高好感爱心加倍）、猫薄荷（15 秒上头摇晃 + 彩虹星光）。
- **三标签控制面板 + 全局快捷键 + 全屏自动避让**：控制面板采用「**⚙ 控制与设置** / **📡 Agent 动态** / **🏆 成就与图鉴**」三标签结构，集中管理番茄钟、猫体缩放（`0.8x` / `1.0x` / `1.25x`）、开机自启、**10 项成长成就**（每项解锁 `+5` 好感）与 **4 种垂钓图鉴**；内置零依赖 Win32 全局快捷键（`Ctrl+Alt+H` 老板键隐藏/显示、`Ctrl+Alt+D` 勿扰、`Ctrl+Alt+P` 番茄钟）及全屏应用自动隐藏。
- **多源 AI Agent 联动生态（CLI + Hooks + MCP）**：通过 [`agent_bridge.py`](xiaohei/agent_bridge.py) 维护多 Agent 并行状态池与优先级仲裁（`waiting > failed > running > thinking > done > idle`）及最近 25 条通知收件箱；支持状态配色来源徽标气泡（`AG`/`CC`/`CLI`/`MCP`）与 5 类可点击快捷动作（`open` / `focus` / `copy` / `code` / `rerun`），内置 **Antigravity / Claude Code Hooks** 与零依赖 stdio **MCP Server**（[`pet_mcp.py`](pet_mcp.py)）。

---

## 实景与图鉴展示

### 1. 全姿态毛色统一 & 好感度换装图鉴
所有姿态与头饰均由项目内置 `CatRig` 与 `Renderer` 离屏真 Alpha 实时合成，支持 `0.8x / 1.0x / 1.25x` 无损缩放。

<img src="docs/images/poses-and-wardrobe.png" alt="小黑全姿态与好感度换装图鉴" width="96%" />

### 2. 物理玩具、零食彩蛋 & 外部 AI Agent 状态桥接
左侧为全桌面独立物理玩具与零食互动效果；右侧为通过 `pet_ctl.py` 驱动小黑实时展示 AI 任务阶段、进度条与完工欢呼的效果。

<img src="docs/images/toys-and-agent-bridge.png" alt="物理玩具与外部 AI Agent 状态桥接实景" width="96%" />

---

## 1 分钟快速上手

### 环境要求
- **操作系统**：Windows 10 / 11（支持高 DPI 缩放）
- **Python**：Python 3.10+（推荐 3.11–3.14）

### 方式一：源码直接运行（推荐开发者）

```powershell
git clone https://github.com/jason131415/xiaohei-desktop-pet.git
cd xiaohei-desktop-pet

python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

python pet.py
```

创建好 `.venv` 后，平时也可以直接双击仓库根目录的 [`start.bat`](start.bat) 无黑框静默启动（脚本会自动优先使用项目内 `.venv`）。

### 方式二：打包为独立 `.exe`（方便分享给无 Python 环境的电脑）

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
```

仓库内置两种 PyInstaller 打包脚本，均会自动打入 `assets/`（含 `assets/rig/` 与多尺寸应用图标 `assets/xiaohei.ico`）：

| 打包方式 | 执行脚本 | 产物路径 | 特点与适用场景 |
|---|---|---|---|
| **目录版（推荐）** | [`build.bat`](build.bat) | `dist\XiaoheiPet\XiaoheiPet.exe` | 启动秒开，适合日常长期自用或压缩整个文件夹分享 |
| **单文件版** | [`build_onefile.bat`](build_onefile.bat) | `dist\XiaoheiPet.exe` | 单个独立 `.exe` 随手发给朋友，首次解压启动稍慢 1–2 秒 |

---

## 互动玩法与成长体系

### 日常鼠标与分部位互动
- **左键摸头 / 身体 / 尾巴**：不同部位有独立反馈（摸头呼噜加好感、戳肚子踢脚、扯尾巴飞机耳）；快速连点触发解压连击与 Q 弹形变。
- **左键长按拖拽**：拎起后颈随移动速度做物理钟摆晃动，松手自由落体带落地缓冲；来回猛晃会触发头晕转星彩蛋。
- **悬停与双击**：光标悬停靠近触发招手打招呼；双击弹出傲娇反应；左键点击快递纸箱触发破箱突袭；钓鱼咬钩时点击小黑即可提竿。
- **气泡与底带交互**：点击带右上角 `↗` 角标的 Agent 气泡即可执行跳转（打开日志/URL、切回窗口、复制报错、跳转 IDE 文件行号或一键重跑）；多任务并行时点击底部 `N任务` 状态带可在各活跃 Agent 间轮切。
- **右键菜单 / 系统托盘 / 全局快捷键**：支持 `Ctrl+Alt+H` 老板键隐藏/显示、`Ctrl+Alt+D` 切换勿扰、`Ctrl+Alt+P` 启停/暂停番茄钟；前台运行全屏游戏/视频时自动隐藏避让（番茄钟后台照常计时）。

### 好感度等级与头饰解锁
好感度随撸猫、喂食、陪玩、钓鱼与完成番茄钟持续累积，分为 6 档关系：**陌生 → 认识 → 熟悉 → 亲近 → 信赖 → 挚友**，并自动解锁以下装扮：

| 头饰 / 装扮 | 解锁条件 | 说明 |
|---|---|---|
| 🎀 **小领结** | 好感度 `0`（初始可用） | 经典红领结金扣，随时佩戴 |
| 🧣 **暖橙围巾** | 好感度 `≥ 10` | 带随风轻摆动画的暖橙条纹围巾 |
| 🕶 **酷黑墨镜** | 好感度 `≥ 30` | 带高光反光的硬核墨镜 |
| 👒 **夏日草帽** | 好感度 `≥ 60` | 宽檐红丝带草帽 |
| 🎅 **圣诞帽** | 好感度 `≥ 100` | 带摆动绒球的节日红帽 |
| 👓 **专注金边眼镜** | 番茄钟专注中自动佩戴 | 专注期间自动戴上，休息/结束自动摘下 |

### 三款零食与桌面垂钓战利品

| 分类 | 名称 | 效果 / 彩蛋 |
|---|---|---|
| **零食** | 🐟 小鱼干 | 好感度 `+5`，吃完后地面留下渐隐鱼骨头 |
| **零食** | 🍡 猫条 | 好感度 `+7`，额外爱心粒子与开心情绪 |
| **零食** | 🌿 猫薄荷 | 好感度 `+6`，触发 15 秒上头摇晃 + 彩虹星光彩蛋 |
| **垂钓** | 🎣 桌面钓鱼 | 随机钓出 **肥美小鱼干**（+4）、**稀有金锦鲤**（+8）、**神秘破拖鞋**（+2）或 **空易拉罐**（+2），全部记录进垂钓图鉴 |
| **成就** | 🏆 成长成就 | 内置 10 项成就（摸头连击、捕鼠、逗猫、传球、激光、锦鲤、全图鉴、番茄钟、灵魂挚友等），每解锁 1 项额外 `+5` 好感 |

---

## 外部 AI Agent 状态桥接

小黑内置多源状态池 [`xiaohei/agent_bridge.py`](xiaohei/agent_bridge.py)、命令行桥接工具 [`pet_ctl.py`](pet_ctl.py) 与零依赖 **MCP Server** [`pet_mcp.py`](pet_mcp.py)。多个 AI Agent 和终端构建任务可并行上报状态而不互相覆盖，自动按 `waiting > failed > running > thinking > done > idle` 仲裁主展示，并将历史事件写入通知收件箱（`events.json`）：

```powershell
# 1. 多源上报状态 + 进度条 + 可点击气泡动作（open / focus / copy / code / rerun）
python pet_ctl.py set running "正在生成技术方案" --source workbuddy --step "绘制架构图" --progress 4/6
python pet_ctl.py set waiting "方案已就绪，等你拍板" --source antigravity --focus Antigravity --action-label "切回窗口"
python pet_ctl.py set failed "单测报错" --source cli --code "xiaohei/app.py:88" --action-label "跳报错行"
python pet_ctl.py set failed "构建失败" --source cli --rerun "pytest -q" --action-label "一键重跑"

# 2. 直接托管任意构建/测试命令（实时心跳计时，失败自动落盘日志并绑定点击查看）
python pet_ctl.py run --title "运行单元测试" -- .\.venv\Scripts\python.exe -m unittest discover -s tests

# 3. 查询多源快照、查看通知收件箱、一键安装 Claude Code Hooks 或重置指定来源
python pet_ctl.py get
python pet_ctl.py events --limit 10
python pet_ctl.py install-hooks
python pet_ctl.py reset --source cli

# 4. 远程切换底带显示、音效、勿扰、全屏自动隐藏或全局快捷键
python pet_ctl.py prefs
python pet_ctl.py prefs auto_hide_fullscreen true
python pet_ctl.py prefs global_hotkeys true
```

> 支持的 `state` 取值：`idle` · `thinking` · `running` · `waiting` · `done` · `failed` · `sleeping`。气泡按状态自动着色（等待=琥珀、报错=珊瑚红、完成=翠绿、可点击=亮蓝），左上角显示来源徽标（`AG` / `CC` / `WB` / `CLI` / `MCP`），处于 `waiting` 超时后还会自动二次提醒。

### 常用 AI 工具联动方案

- **Antigravity（原生生命周期 Hooks，全自动）**：内置 [`hooks/antigravity_pet_hook.py`](hooks/antigravity_pet_hook.py) 与模板 [`hooks/antigravity_hooks.example.json`](hooks/antigravity_hooks.example.json)，合并到 `~/.gemini/config/hooks.json` 后自动以 `AG` 来源上报思考、工具调用、等待提问（点击切回 Antigravity）与完成/报错（点击复制错误）。
- **Claude Code（一键安装 Hooks）**：内置 [`hooks/claude_code_pet_hook.py`](hooks/claude_code_pet_hook.py) 与模板 [`hooks/claude_code_hooks.example.json`](hooks/claude_code_hooks.example.json)，执行 `python pet_ctl.py install-hooks` 即可幂等合并到 `~/.claude/settings.json`，自动以 `CC` 来源同步提示提交、工具调用、审批通知与完成状态。
- **任意支持 MCP 的客户端（内置标准 MCP Server）**：在 Claude Desktop / Cursor / Antigravity / Windsurf 中配置运行 `python pet_mcp.py`，即可直接调用 `pet_set_status`、`pet_notify`、`pet_clear_source`、`pet_get_events` 四个标准 MCP 工具，无需手写 shell 命令。
- **豆包桌面端及其他无 Hook 客户端（多进程活跃兜底）**：`SessionMonitor` 默认同时监测 `WorkBuddy`、`Antigravity`、`Doubao` 进程活跃度（可通过 `XIAOHEI_MONITOR_EXE` 逗号分隔自定义），自动唤醒打盹中的小黑陪伴。

### 可选环境变量

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `XIAOHEI_PET_DIR` | `%USERPROFILE%\.workbuddy\pet` | 运行时持久化目录（存放 `status.json`、`events.json`、`prefs.json`、`position.json`、`stats.json`、`pet.log`） |
| `XIAOHEI_MONITOR_EXE` | `WorkBuddy,Antigravity,Doubao` | 逗号分隔的活跃探测目标进程名前缀（大小写不敏感），用于多客户端自动唤醒与过时状态回落 |
| `XIAOHEI_CLAUDE_WINDOW` | `Claude` | Claude Code Hook 触发 `focus` 快捷动作时置前的目标窗口标题关键字 |

---

## 系统架构与目录结构

```text
pet.py (单实例互斥锁 + 异常钩子)
   │
   ▼
xiaohei/app.py (PetApp · 30 FPS 主循环 · 互动 · 自主生活 AI · 番茄钟)
   ├── xiaohei/behavior.py        双层行为状态机 · 5级空闲 · 心情与好感度
   ├── xiaohei/achievements.py    10 项成长成就与 4 种垂钓战利品图鉴引擎
   ├── xiaohei/agent_bridge.py    多源 Agent 状态池 · 优先级仲裁 · 事件收件箱
   ├── xiaohei/rig.py             CatRig 2D 分层骨骼 · 4帧奔跑 · 跳舞 · 垂钓
   ├── xiaohei/renderer.py        真 Alpha 画布合成 · 状态色可点击气泡 · 来源徽标 · 状态带
   ├── xiaohei/toys.py            独立透明玩具窗口 (逗猫棒 / 毛线球 / 激光笔 / 老鼠 / 蝴蝶 / 爪印)
   ├── xiaohei/settings_ui.py     三标签原生控制面板 (设置 / Agent 动态 / 成就图鉴)
   ├── xiaohei/win32_platform.py  高 DPI · 分层窗口 · 托盘 · 全局快捷键 · 全屏避让 · 窗口置前
   ├── xiaohei/audio.py           优先级 + 概率 + 冷却节流音效管理器
   └── xiaohei/storage.py ◄─────► pet_ctl.py / pet_mcp.py / hooks/*
```

### 目录结构

```text
xiaohei-desktop-pet/
├── pet.py                      # 应用启动入口（DPI 感知 + 单实例锁 + 启动 PetApp）
├── pet_ctl.py                  # 外部 AI Agent 状态桥 CLI（支持 run / events / install-hooks）
├── pet_mcp.py                  # 零依赖 JSON-RPC 2.0 stdio MCP Server
├── requirements.txt            # 运行时依赖声明（仅 Pillow）
├── start.bat                   # Windows 一键静默启动脚本（优先 .venv）
├── build.bat                   # PyInstaller 目录版 exe 打包脚本（推荐）
├── build_onefile.bat           # PyInstaller 单文件版 exe 打包脚本
├── gen_frames_from_sit.py      # 从坐姿基准帧批量生成辅助动作帧
├── gen_rig_parts.py            # 从坐姿基准帧拆分 2D 骨骼图层到 assets/rig/
├── normalize_cat_colors.py     # 全姿态精灵炭黑毛色一致性批量校准脚本
├── soundsynth.py               # 程序化合成 12 个 wav 互动音效脚本
├── xiaohei/                    # 核心模块包（13 个模块）
│   ├── app.py                  # PetApp 主控制器与 30 FPS 调度循环
│   ├── agent_bridge.py         # 多源 Agent 状态池、优先级仲裁、TTL 清理与收件箱
│   ├── achievements.py         # 10 项成长成就与 4 种垂钓战利品图鉴
│   ├── behavior.py             # 双层行为状态机与好感度/心情计算
│   ├── rig.py                  # CatRig 2D 分层骨骼与微表情引擎
│   ├── renderer.py             # 画布合成、头饰、纸箱、垂钓、状态色可点击气泡与底带
│   ├── toys.py                 # 独立分层物理玩具与小蝴蝶/爪印系统
│   ├── settings_ui.py          # 原生 tkinter 三标签控制面板（设置/Agent动态/成就图鉴）
│   ├── win32_platform.py       # Win32 API、分层渲染、托盘、全局快捷键与全屏检测
│   ├── storage.py              # 多类型配置与成长数据原子持久化
│   ├── audio.py                # 节流音效播放管理器
│   ├── logging_util.py         # 日志记录与未捕获异常钩子
│   └── config.py               # 全局参数、生物钟、台词库与默认偏好
├── hooks/
│   ├── antigravity_pet_hook.py         # Antigravity 生命周期 Hook（多源 AG + 可点击动作）
│   ├── antigravity_hooks.example.json  # Antigravity hooks.json 配置模板
│   ├── claude_code_pet_hook.py         # Claude Code 生命周期 Hook（多源 CC + 可点击动作）
│   └── claude_code_hooks.example.json  # Claude Code settings.json Hook 模板
├── tests/
│   └── test_core.py            # 28 项核心逻辑、毛色一致性、成就、快捷键与 Agent v2 回归测试
├── assets/
│   ├── xiaohei.ico             # 多尺寸 Windows 应用与托盘图标
│   ├── frames/                 # 猫精灵基础帧 + 老鼠多帧 + 玩具/零食素材
│   ├── rig/                    # 分层骨骼图层、奔跑/跳舞/钓鱼姿态与 rig_meta.json
│   └── sounds/                 # 12 个内置 wav 互动音效
└── docs/
    └── images/                 # README 展示图与图鉴素材
```

---

## 本地开发与验证

运行全部 28 项单元测试（测试脚本中毛色均值回归校验用到 `numpy`，开发测试环境可补装 `pip install numpy`）：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

如果你修改或新增了精灵图素材，可以使用内置工具脚本重新拆图与统一毛色：

```powershell
# 重新拆分坐姿骨骼图层
python gen_rig_parts.py

# 校准全姿态精灵毛色至 sit_whole.png 炭黑基准
python normalize_cat_colors.py

# 重新合成音效 wav 文件
python soundsynth.py
```

---

## Roadmap

- [x] 30 FPS 程序化 2D 分层骨骼引擎（呼吸、追眼、4 阶段眨眼、柔韧摇尾、4 帧真实奔跑）
- [x] 全姿态毛色一致性统一校准（坐姿 / 奔跑 / 跳舞 / 垂钓 / 拎起 / 趴睡 / 伸懒腰）
- [x] 全桌面物理玩具（逗猫棒、毛线球、激光笔、5 态活体老鼠）与 3 款零食
- [x] 分部位撸猫、好感度 5 款头饰换装、搞笑跳舞、桌面垂钓与 3 时段自主生活 AI
- [x] 三标签控制面板、原生 Win32 系统托盘、全局快捷键（老板键/勿扰/番茄钟）与全屏自动避让
- [x] 10 项成长成就徽章与 4 种垂钓战利品图鉴
- [x] 多源 Agent 状态池、状态色可点击气泡（5 类动作）、通知收件箱、Antigravity & Claude Code Hooks 与标准 MCP Server（`pet_mcp.py`）
- [ ] 支持多皮肤 / 自定义猫咪花色主题（三花、橘猫、布偶等）
- [ ] GitHub Releases 自动化构建与签名分发（免本地打包）

---

## 参与贡献

欢迎提交 Issue 反馈问题、分享有趣的新整活点子，或直接发起 Pull Request！提交前请运行 `python -m unittest discover -s tests -v` 确保全部回归测试通过。

如果这只蹲在桌面上的小黑猫给你带来了好心情或工作陪伴，欢迎点一个 **Star** 支持！

## 开源许可

本项目基于 [MIT License](LICENSE) 开源。
