"""全局路径、常量、行为参数、台词库与默认配置。"""
from __future__ import annotations

import os
import sys

# ---------- 路径常量 ----------
if getattr(sys, "frozen", False):
    BASE_DIR = sys._MEIPASS  # type: ignore[attr-defined]
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ASSETS_DIR = os.path.join(BASE_DIR, "assets")
SPRITE_PNG = os.path.join(ASSETS_DIR, "sprite.png")
APP_ICON = os.path.join(ASSETS_DIR, "xiaohei.ico")
SOUNDS_DIR = os.path.join(ASSETS_DIR, "sounds")
FRAMES_DIR = os.path.join(ASSETS_DIR, "frames")
RIG_DIR = os.path.join(ASSETS_DIR, "rig")

IDLE_FRAME_FILES = (
    "frame_0_sit.png",
    "frame_1_blink.png",
    "frame_2_yawn.png",
    "frame_3_lick.png",
    "frame_4_stretch.png",
    "frame_5_wave.png",
    "frame_6_paw.png",
)

USER_PET_DIR = os.environ.get(
    "XIAOHEI_PET_DIR",
    os.path.join(os.path.expanduser("~"), ".workbuddy", "pet"),
)
STATUS_JSON = os.path.join(USER_PET_DIR, "status.json")
POSITION_JSON = os.path.join(USER_PET_DIR, "position.json")
PREFS_JSON = os.path.join(USER_PET_DIR, "prefs.json")
STATS_JSON = os.path.join(USER_PET_DIR, "stats.json")
EVENTS_JSON = os.path.join(USER_PET_DIR, "events.json")
LOG_PATH = os.path.join(USER_PET_DIR, "pet.log")

MONITOR_EXE_NAME = os.environ.get("XIAOHEI_MONITOR_EXE", "WorkBuddy,Antigravity,Doubao")
SINGLE_INSTANCE_MUTEX = "Global\\XiaoheiDesktopPetSingleInstance"

# ---------- 默认偏好 ----------
DEFAULT_PREFS = {
    "show_strip": True,
    "show_step_text": True,
    "show_progress_bar": True,
    "show_count": True,
    "compact": False,
    "sound": True,
    "dnd": False,              # 勿扰模式：暂停自言自语、光标扑击和调皮整活
    "mischief": True,          # 调皮整活总开关（爪印、偶发轻推光标、假通知、边缘偷看）
    "mouse_auto_respawn": True,  # 抓到老鼠后自动续放下一只
    "pet_scale": 1.0,          # 猫体缩放（0.8 小 / 1.0 中 / 1.25 大）
    "pomodoro_focus_min": 25,  # 番茄钟专注时长（分钟）
    "pomodoro_break_min": 5,
    "accessory": "none",
    "autoplay_level": "normal",  # 自主玩耍频率：off / normal / lively
    "auto_hide_fullscreen": True,  # 前台全屏应用（游戏/视频/演示）时自动隐藏避让
    "global_hotkeys": True,      # 全局快捷键（Ctrl+Alt+H/D/P）
    "waiting_remind_sec": 60,    # Agent 等待审批超时二次提醒（秒）
}

HOTKEY_HINT = "Ctrl+Alt+H 隐藏/显示 · Ctrl+Alt+D 勿扰 · Ctrl+Alt+P 番茄钟"

PET_SCALE_CHOICES = (
    ("小 (0.8x)", 0.8),
    ("中 (1.0x)", 1.0),
    ("大 (1.25x)", 1.25),
)

# ---------- 默认统计 ----------
DEFAULT_STATS = {
    "total_pats": 0,
    "last_seen": 0.0,
    "launches": 0,
    "affection": 0,
    "feeds_today": 0,
    "last_feed_date": "",
    "pomodoro_cycles": 0,
    "mice_caught": 0,
    "max_combo": 0,
    "wand_catches": 0,
    "yarn_rally_max": 0,
    "laser_catches": 0,
    "fish_caught": 0,
    "catches_fish": 0,
    "catches_koi": 0,
    "catches_slipper": 0,
    "catches_can": 0,
    "unlocked_achievements": "",
}

# ---------- 渲染常量（30 FPS 丝滑程序化骨骼渲染）----------
WIN_W, WIN_H = 220, 220
CAT_SIZE = 160
ANIM_FPS = 30
TRANS_KEY = "#00ff00"

WIN_FONT = "C:/Windows/Fonts/segoeui.ttf"
CJK_FONT_CANDIDATES = (
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyhl.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "C:/Windows/Fonts/simfang.ttf",
)

STATES = ("idle", "thinking", "running", "waiting", "done", "failed", "sleeping")

# ---------- 行为状态机 ----------
MAIN_BEHAVIORS = {
    "sit":        (45,      3.0,      6.0,      14.0),
    "lookaround": (15,      6.0,      3.0,      7.0),
    "groom":      (10,     10.0,      4.0,      7.0),
    "stretch":    (5,      15.0,      2.0,      3.0),
    "yawn":       (4,      12.0,      1.8,      2.5),
    "paw_lick":   (4,      12.0,      3.0,      5.0),
}

MICRO_ACTIONS = {
    "ear_twitch":  (0.07, 3.0, 0.4, 0.8),
    "tail_flick":  (0.05, 4.0, 0.5, 1.0),
    "nose_lick":   (0.03, 6.0, 0.8, 1.4),
    "slow_blink":  (0.04, 5.0, 0.3, 0.6),
}

BEHAVIOR_FRAME_MAP = {
    "sit":        0,
    "lookaround": 0,
    "groom":      3,
    "stretch":    4,
    "yawn":       2,
    "paw_lick":   3,
    "paw_swipe":  6,
}

BEHAVIOR_CHECK_INTERVAL = 1.0
MICRO_CHECK_INTERVAL = 0.5

HOVER_WAVE_DELAY = 0.8
WAVE_DURATION = 1.2
WAVE_COOLDOWN = 6.0

# ---------- 物理与弹性反馈 ----------
GRAVITY = 1800.0
TERMINAL_VELOCITY = 900.0
LANDING_DURATION = 0.35
SQUISH_DURATION = 0.28  # 捏猫/落地 Q 弹形变时长

# ---------- 光标互动（已按 30 FPS 校准）----------
CURSOR_POUNCE_DIST = 70
POUNCE_CHANCE_PER_TICK = 0.007
POUNCE_COOLDOWN = 6.0
POUNCE_WINDUP = 0.22
POUNCE_DURATION = 0.35

# ---------- 桌面老鼠（基础逻辑像素值，已按 30 FPS 校准，运行时按 DPI 缩放）----------
MOUSE_SIZE = 64
MOUSE_ROAM_SPEED = 0.85
MOUSE_FLEE_SPEED = 1.65
MOUSE_FLEE_DIST = 210
MOUSE_CATCH_DIST = 95
MOUSE_HIDE_CHANCE = 0.0007
MOUSE_HIDE_DURATION = 2.5
MOUSE_DIRECTION_CHANGE = 0.012
CAT_CHASE_SPEED = 3.2
CAT_CHASE_VIEW_DIST = 900

# ---------- 喂鱼 ----------
FEED_AFFECTION = 5
FEED_DAILY_LIMIT = 5
FEED_FULL_COUNT = 3
FEED_FULL_DURATION = 30.0
FISH_FALL_SPEED = 2.5
EAT_DURATION = 2.5
FISH_SIZE = 80
FISHBONE_DURATION = 3.2
CATNIP_DURATION = 15.0
PERCH_POLL_INTERVAL = 0.06
BOX_AMBUSH_DIST = 165
SNACK_META = {
    "fish":   {"label": "小鱼干", "affection": 5},
    "treat":  {"label": "猫条",   "affection": 7},
    "catnip": {"label": "猫薄荷", "affection": 6},
}

# ---------- 全桌面物理毛线球（v6 重做，逻辑像素，运行时按 DPI 缩放）----------
YARN_SIZE = 64
YARN_BALL_SIZE = 54
YARN_CANVAS_SIZE = 160
YARN_GRAVITY = 1450.0
YARN_AIR_DRAG = 0.992
YARN_FLOOR_FRICTION = 0.94
YARN_FRICTION = 0.97
YARN_BOUNCE = 0.62
YARN_MAX_SPEED = 1450.0
YARN_CAT_PUSH = 4.0
YARN_TAIL_NODES = 12
YARN_CATCH_DIST = 92
YARN_TANGLE_DURATION = 3.0
YARN_TANGLE_CHANCE = 0.14
YARN_COLORS = (
    ("草莓红", (222, 68, 78), (156, 36, 46), (255, 148, 154)),
    ("牛仔蓝", (68, 132, 218), (38, 82, 152), (145, 195, 255)),
    ("奶酪黄", (236, 178, 52), (172, 118, 22), (255, 224, 132)),
    ("薄荷绿", (72, 192, 148), (38, 130, 96), (154, 236, 204)),
)

# ---------- 物理绳摆逗猫棒（v6 重做，逻辑像素，运行时按 DPI 缩放）----------
WAND_SIZE = 80
WAND_CANVAS_SIZE = 260
WAND_ROD_LEN = 44
WAND_STRING_LEN = 72
WAND_SWING_SPEED = 1.5
WAND_CATCH_DIST = 92
WAND_JUMP_DECAY = 0.93
WAND_STALK_DIST = 340
WAND_TEASE_SPEED = 520.0
WAND_TUG_BREAK_DIST = 155
WAND_TUG_MAX_DURATION = 3.2

# ---------- 解压整活：纸箱 / 爪印 / 轻推光标 / 连击 ----------
BOX_POP_DURATION = 1.4      # 点击纸箱后猫蹦出来的展示时长
PAW_PRINT_SIZE = 34
PAW_PRINT_LIFETIME = 2.6
PAW_PRINT_MAX_COUNT = 4
PAW_PRINT_INTERVAL = 0.45   # 追逐时每隔多久留一个爪印
MISCHIEF_CHECK_INTERVAL = 35.0
MISCHIEF_PROB = 0.35
COMBO_WINDOW = 1.1          # 连点解压连击窗口（秒）

# ---------- 番茄钟 ----------
POMODORO_FOCUS = 25 * 60
POMODORO_BREAK = 5 * 60

# ---------- 粒子系统（爱心 + 星星）----------
HEART_LIFETIME = 1.3
HEART_RISE_SPEED = 55.0
HEART_SWAY_AMP = 8.0
HEART_START_SIZE = 14
HEART_END_SIZE = 8
HEART_MAX_COUNT = 12
SPARKLE_LIFETIME = 0.75
SPARKLE_MAX_COUNT = 16

# ---------- 渐进式空闲等级 & 自动睡眠 ----------
IDLE_LEVEL_THRESHOLDS = (0, 25, 50, 90, 140)
IDLE_LEVEL_NAMES = ("alert", "relaxed", "bored", "sleepy", "dozing")
SLEEP_AFTER_INACTIVITY = 180.0
SLEEP_CHECK_INTERVAL = 2.0


# ---------- v11 头饰换装（好感度解锁）& 戏精老鼠台词 & 彩蛋参数 ----------
ACCESSORIES = (
    ("none",       "无装饰",     0),
    ("bowtie",     "🎀 小领结",   0),
    ("scarf",      "🧣 暖橙围巾", 10),
    ("sunglasses", "🕶 酷黑墨镜", 30),
    ("straw_hat",  "👒 夏日草帽", 60),
    ("santa_hat",  "🎅 圣诞帽",  100),
)
ACCESSORY_KEYS = {k for k, _label, _req in ACCESSORIES}

CURSOR_NAP_IDLE = 45.0
DIZZY_DURATION = 3.2
MOUSE_CARRY_DURATION = 3.2

MOUSE_QUIPS = {
    "startled": ["哇!!", "救命!", "被发现了!", "溜了溜了"],
    "fleeing":  ["别追我!", "吃不得!", "不好吃!", "腿抽筋了", "救命啊—"],
    "cornered": ["投降!", "饶命喵!", "QAQ", "别吃我!"],
    "peek":     ["安全了吗?", "没抓着~", "略略略"],
}


# ---------- v13 搞笑跳舞 & 桌面垂钓 ----------
DANCE_DURATION = 18.0
FISHING_WAIT_RANGE = (4.5, 10.0)
FISHING_BITE_DURATION = 2.4
FISHING_PULL_DURATION = 1.0
FISHING_CELEBRATE_DURATION = 2.6

# (key, label, weight, affection, quip)
FISHING_CATCHES = (
    ("fish",    "肥美小鱼干", 45, 4, "钓到大鱼啦！今晚加餐！"),
    ("koi",     "稀有金锦鲤", 18, 8, "哇！！传说中的金色锦鲤！！好运爆棚！"),
    ("slipper", "神秘破拖鞋", 20, 2, "……谁把破拖鞋扔桌面底下了？"),
    ("can",     "空易拉罐",   17, 2, "费了半天劲就钓了个空罐头喵……"),
)


# ---------- v14 自主生活 AI（巡逻 / 追蝴蝶 / 生物钟 / 防打扰）----------
AUTOPLAY_LEVEL_CHOICES = (
    ("关闭", "off"),
    ("适中（默认）", "normal"),
    ("精力旺盛", "lively"),
)
AUTOPLAY_INTERVALS = {
    "normal": (26.0, 48.0),
    "lively": (12.0, 24.0),
}
BUTTERFLY_SIZE = 48

# ---------- 音效配置 ----------
DONE_CHIME_WAV = "done_chime.wav"

SOUNDS = {
    "pat_normal":  "pat_normal.wav",
    "pat_happy":   "pat_happy.wav",
    "pat_annoyed": "pat_annoyed.wav",
    "drag":        "drag.wav",
    "dblclick":    "dblclick.wav",
    "wake":        "wake.wav",
    "mutter":      "mutter.wav",
    "land":        "land.wav",
    "pounce":      "pounce.wav",
    "dance":       "dance_beat.wav",
    "fish_splash": "fish_splash.wav",
}

SOUND_META = {
    "pat_normal":  {"priority": 2, "probability": 1.0, "cooldown": 0.12},
    "pat_happy":   {"priority": 3, "probability": 1.0, "cooldown": 0.12},
    "pat_annoyed": {"priority": 4, "probability": 1.0, "cooldown": 0.3},
    "drag":        {"priority": 2, "probability": 1.0, "cooldown": 0.5},
    "dblclick":    {"priority": 3, "probability": 1.0, "cooldown": 0.3},
    "wake":        {"priority": 3, "probability": 1.0, "cooldown": 0.5},
    "mutter":      {"priority": 1, "probability": 0.6, "cooldown": 1.0},
    "land":        {"priority": 2, "probability": 0.8, "cooldown": 0.2},
    "pounce":      {"priority": 3, "probability": 1.0, "cooldown": 0.25},
    "done_chime":  {"priority": 5, "probability": 1.0, "cooldown": 0.5},
    "dance":       {"priority": 2, "probability": 1.0, "cooldown": 1.55},
    "fish_splash": {"priority": 4, "probability": 1.0, "cooldown": 0.6},
}

# ---------- 性格系统：心情、好感度与台词库 ----------
MOODS = ("normal", "happy", "sleepy", "annoyed", "lonely")
AFFECTION_LEVEL_NAMES = ("陌生", "认识", "熟悉", "亲近", "信赖", "挚友")

QUIPS = {
    "greet":          ["你回来啦", "诶，是你", "我等你半天了", "可算想起我了"],
    "pat_normal":     ["喵~", "嗯…", "Q弹！", "手挺暖和", "再捏一下"],
    "pat_happy":      ["呼噜噜~", "别停啊", "好舒服！", "要融化啦", "涡轮呼噜启动"],
    "pat_annoyed":    ["别揉成大饼啦！", "毛都秃了", "我咬人啊", "手酸不酸啊你"],
    "drag":           ["放我下来！", "晕…", "你轻点啊", "别晃了", "我要吐了"],
    "wake":           ["困…", "唔…几点了", "别吵", "刚梦见吃鱼"],
    "mutter":         ["有点无聊", "今天天气不错", "想吃小鱼干", "发会儿呆", "唔…"],
    "stretch":        ["伸个懒腰", "唔——啊", "腰好酸"],
    "lookaround":     ["嗯？", "有动静？", "看看"],
    "lonely":         ["你在吗…", "理理我嘛", "陪我玩会儿", "好无聊啊"],
    "dblclick":       ["别戳了！", "吓我一跳！", "喵！"],
    "box_enter":      ["纸箱是我的！", "暗中观察…", "谁也看不见我"],
    "box_pop":        ["吓一跳吧！", "抓到你偷看！", "Surprise！喵！", "不许拆快递！"],
    "nudge":          ["别光看屏幕，看我！", "手滑了吧~", "鼠标借我拨一下", "喵哈哈！"],
    "peek":           ["暗中观察…", "你在干嘛呢？", "我没在偷看！"],
    "wand_stalk":     ["盯紧了…", "别晃啦！", "看我抓住它", "准备起跳…"],
    "wand_teased":    ["可恶！差一点！", "你耍我！", "晃慢点嘛！", "哼，下次一定抓到"],
    "wand_catch":     ["抓到了！是我的！", "咬住啦！休想抢！", "哈哈！别想跑！", "喵呜~按住了！"],
    "wand_tug_break": ["哎呀被抢走了！", "力气好大！再来！", "羽毛飞啦！", "哼！放手啦！"],
    "wand_tug_win":   ["战利品归我啦~", "嘿嘿，赢了！", "好玩的羽毛~"],
    "yarn_pass":      ["接球！", "拍回去啦！", "再来一球！", "看我猫爪扣杀！"],
    "yarn_kick":      ["哒哒哒猛踢！", "毛线球真好玩~", "抱住不放！"],
    "yarn_tangle":    ["呜哇！缠住了！", "救命，线绕头上了！", "别笑！帮我解开！", "毛线造反啦！"],
    "treat_eat":      ["猫条太香啦！炫光！", "再来一根嘛~", "幸福得要飞起来了！"],
    "catnip_high":    ["哇啊…天在转！", "猫薄荷上头啦！喵呜！", "我是最快的黑闪电！", "嘿嘿嘿…飘起来了~"],
    "box_ambush":     ["纸箱伏击！吓到了吧！", "暗中出击！喵哈哈！", "伏击大成功！"],
    "laser_pin":      ["按住红点啦！", "看它往哪跑！", "咦？爪子下怎么没了？"],
    "mouse_respawn":  ["又钻出一只老鼠！", "下一只猎物出现！", "继续抓鼠！"],
    "fake_alert": [
        "系统警告：小鱼干余额不足",
        "检测到摸鱼行为，罚摸猫 3 次",
        "CPU 温度正好，适合趴上面睡",
        "紧急通知：该喝水伸懒腰啦",
        "发现可疑光标，准备拦截！",
    ],
    "pat_head":      ["呼噜呼噜~最喜欢摸头了", "嗯…再挠挠下巴", "好舒服呀~", "喵呜♥"],
    "pat_belly":     ["别摸肚子！痒！", "肚子是禁区！踢你哦！", "哎呀不许戳肚皮！"],
    "pat_tail":      ["尾巴不准碰！", "瞪你一眼！不许扯尾巴", "飞机耳警告！"],
    "mouse_gift":    ["给你的战利品！快夸我~", "抓到了！放你手边当加餐", "本喵的礼物，收好！"],
    "cursor_nap":    ["借你鼠标靠一会儿~", "鼠标暖暖的，打个盹…", "你不点的话我先趴着啦"],
    "cursor_nap_wake": ["呀！鼠标动了！", "吓我一跳！你回来了呀"],
    "dizzy":         ["别晃啦…天在转…", "头晕 @_@", "世界在旋转喵…"],
    "night_owl":     ["还不睡吗，我都困了…", "深夜猫头鹰模式启动！", "熬夜对眼睛不好哦，早点休息~"],
    "work_break":    ["忙了一小时啦，起来伸个懒腰吧~", "喝口水歇会儿，我陪你！"],
    "morning_greet": ["早安！伸个大懒腰~", "新的一天也要一起摸鱼吗？"],
    "midday_nap":    ["中午阳光好好，想晒太阳打盹…", "吃午饭了吗？"],
    "dance":         [
        "动次打次！看我的猫猫迪斯科！",
        "左三圈右三圈，小肚子扭起来！",
        "这波舞姿能拿喵界冠军吧？",
        "别光干活，快跟我一起摇摆！",
        "社恐？不存在的，本喵天生舞王！",
    ],
    "fish_start":    ["甩竿！今天必钓大鱼！", "姜太公钓鱼，愿者上钩喵~", "嘘…别吵，我在等大鱼"],
    "fish_bite":     ["！咬钩了！快点我提竿！", "有大货！浮漂沉下去啦！", "哇！拉得好重，快收竿！"],
    "auto_patrol":     ["巡逻一下领地~", "溜达溜达活动腿脚", "换个风水宝地坐着"],
    "butterfly_spot":  ["咦？有只小蝴蝶！", "亮晶晶的！抓它！", "盯紧小虫子…"],
    "butterfly_catch": ["抓到啦！本喵身手矫健~", "哈哈！逃不出我的猫掌心！", "小蝴蝶归我啦！"],
    "butterfly_miss":  ["诶？飞走了…", "差一点点！可恶！", "算了，本喵不跟小虫子计较"],
    "auto_perch":      ["爬到窗口上看看你在干嘛~", "这里视野真好！", "借你的窗口边缘趴一会儿"],
    "auto_fish":       ["无聊，自己钓会儿鱼吧~", "趁你忙，本喵去摸条鱼！"],
    "auto_dance":      ["突然来感觉了！蹦一小段！", "活动筋骨，猫猫摇摆~"],
}

SAY_DURATION = 2.8
MOOD_DECAY = 40.0
PAT_ANNOY_WINDOW = 3.5
PAT_ANNOY_COUNT = 10  # 放宽烦躁阈值，让解压连点更爽
LONELY_AFTER = 45.0
LONELY_CHECK_INTERVAL = 25.0
MUTTER_CHECK_INTERVAL = 14.0
MUTTER_PROB = 0.18
