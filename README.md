# 小黑桌面宠物 (Xiaohei Desktop Pet)

一只蹲坐在 Windows 桌面上的灵动互动小黑猫。基于 Python + tkinter 分层透明窗口与 **30 FPS 程序化 2D 分层骨骼引擎**实现，支持眼神追踪、呼吸起伏、独立摇尾与抖耳、拖拽惯性、解压整活互动、独立控制面板、系统托盘图标、番茄钟陪伴与外部 Agent 状态桥接。

![黑猫坐姿](assets/frames/frame_0_sit.png)

## 功能特性（v7 全面升级）

- **全姿态毛色统一（v7）**：将挥手、拍击、奔跑 4 帧、悬空拎起、趴睡、伸懒腰等所有姿态的毛色亮度与冷暖基准统一校准至 `sit_whole.png` 炭黑色，同时保留金色眼瞳、粉色耳内/肉垫与白色胸毛。
- **独立控制面板 + 系统托盘 + 精简右键菜单（v7）**：
  - 右键菜单瘦身为 `玩具` / `喂食` / `整活` / `番茄钟` 4 组子菜单 + `⚙ 打开设置面板…`；
  - 独立分组卡片式**控制面板**（`xiaohei/settings_ui.py`）：集中管理成长档案、快捷互动、三款零食喂食、番茄钟时长与控制、**猫体实时缩放（小 0.8x / 标准 1.0x / 大 1.25x）**、底带显示选项、老鼠自动续放与 **Windows 开机自启**；
  - 零依赖原生 Win32 **系统托盘图标**：左键打开控制面板，右键快捷切换勿扰/音效/重置位置/退出。
- **30 FPS 无缝 5 姿态与 4 帧真实奔跑步态**：实时驱动胸腹呼吸起伏、头部延迟跟随、瞳孔追踪光标/玩具、按情绪切换频率的独立摇尾、无重影抖耳以及拖拽物理惯性。
- **玩具与小功能全线增强（v6–v7）**：
  - **逗猫棒**：木杆 + 弹性细线 + 羽毛铃铛弹簧绳摆物理、飘落羽毛粒子、盯梢/高空诱跳/快速戏耍/咬住拔河玩法；
  - **毛线球**：独立全桌面透明窗口可拖拽抛扔、四色双击切换、柔体毛线拖尾、猫满屏追球回传连击与缠线彩蛋；
  - **激光笔**：更跟手的光标追踪与轻微手部微颤；抓到后爪子按住红点 0.5 秒再近距离窜逃，并累计连抓战绩；
  - **放只老鼠**：高 DPI 墙角追捕修复、逃跑惊慌感叹号提示、抓完自动续放开关；
  - **快递纸箱**：箱体微晃 + 侧面探出摇晃小尾巴，支持**埋伏突袭**（逗猫棒或老鼠靠近纸箱时破箱而出）；
  - **窗口栖息**：60ms 高频跟手随窗口移动，空闲时会在窗口顶边悠闲踱步；
  - **三款零食喂养**：🐟 小鱼干（+5 好感，吃完留下渐隐鱼骨）、🍡 猫条（+7 好感，额外爱心与开心情绪）、🌿 猫薄荷（+6 好感，触发 15 秒上头摇晃+彩虹星光彩蛋）；
  - **番茄钟助手**：支持 15/25/45 分钟专注与 5/10 分钟休息自定义、暂停/继续、跳过阶段，专注期间自动戴上圆框金边小眼镜。

## 运行方式

需要 Python 3.10+：

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python pet.py
```

也可以直接双击 `start.bat`。

### 打包 exe

```bash
pip install pyinstaller
build.bat
```

产物位于 `dist/XiaoheiPet/XiaoheiPet.exe`（`assets/rig/` 会随 `assets` 目录自动打入）。

### 运行单元测试

```bash
python -m unittest discover -s tests -v
```

## 项目结构

```text
pet.py                      启动入口（异常钩子 + 单实例锁 + 启动 PetApp）
pet_ctl.py                  外部状态桥 CLI（读写 status.json / prefs.json）
requirements.txt            依赖声明（Pillow）
soundsynth.py               音效合成脚本
normalize_cat_colors.py     全姿态精灵毛色统一校准脚本
gen_frames_from_sit.py      从坐姿基准帧生成其他动画帧
gen_rig_parts.py            从坐姿基准帧拆分 2D 骨骼图层到 assets/rig/
start.bat / build.bat       Windows 启动与 PyInstaller 打包脚本
xiaohei/
  config.py                 全局路径、30 FPS 参数、零食/行为配置与台词库
  logging_util.py           文件日志与未捕获异常钩子
  storage.py                status / prefs / position / stats 多类型原子持久化
  audio.py                  带优先级、概率与冷却节流的音效管理器
  win32_platform.py         DPI 感知、单实例锁、LayeredRenderer、系统托盘与开机自启
  settings_ui.py            独立分组卡片式控制与设置面板（原生 tkinter）
  rig.py                    CatRig 2D 分层骨骼与微表情实时合成引擎
  renderer.py               精灵加载、专注眼镜、零食/鱼骨、摇尾纸箱与粒子渲染
  behavior.py               双层行为状态机、渐进空闲等级与好感度计算
  toys.py                   独立分层玩具（逗猫棒/毛线球/激光笔/老鼠/爪印）
  app.py                    PetApp 主控制器（30 FPS 主循环、互动、物理、番茄钟与菜单）
tests/
  test_core.py              核心逻辑、毛色一致性、玩具与 v7 全特性单元测试
assets/
  frames/                   7 帧猫精灵 + 4 个玩具精灵
  rig/                      分层骨骼 PNG 图层与 rig_meta.json 锚点元数据
  sounds/                   10 个 wav 音效
```

## 环境变量（可选）

- `XIAOHEI_PET_DIR`：自定义运行时数据目录（默认 `%USERPROFILE%\.workbuddy\pet`）
- `XIAOHEI_MONITOR_EXE`：自定义活跃探测目标进程名（默认 `WorkBuddy.exe`）

## 许可

MIT License
