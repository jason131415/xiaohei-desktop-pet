"""宠物状态桥 CLI。

用法：
    python pet_ctl.py set <state> [msg] [--step "<子步骤>"] [--progress <cur>/<total>]
                          [--open <路径或URL> | --focus <窗口标题> | --copy <文本>]
                          [--action-label "<提示标签>"]
    python pet_ctl.py run [--title "<任务名>"] [--log <日志路径>] -- <命令...>
    python pet_ctl.py get
    python pet_ctl.py reset
    python pet_ctl.py prefs [key] [true|false]    # 列出 / 设置 / 恢复

state 取值：idle / thinking / running / waiting / done / failed / sleeping

进度会被写进 status.json 的 progress 字段，由小黑在气泡下方画一条进度条 + 文字。
传入 --open / --focus / --copy 时，小黑气泡右上角会出现可点击标记，点击气泡即可跳转执行。
prefs 控制宠物底带与互动开关：show_strip / show_step_text / show_progress_bar / show_count /
compact / sound / dnd / auto_hide_fullscreen / global_hotkeys。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from collections import deque

USER_PET_DIR = os.environ.get(
    "XIAOHEI_PET_DIR",
    os.path.join(os.path.expanduser("~"), ".workbuddy", "pet"),
)
STATUS_JSON = os.path.join(USER_PET_DIR, "status.json")
PREFS_JSON = os.path.join(USER_PET_DIR, "prefs.json")
LAST_RUN_LOG = os.path.join(USER_PET_DIR, "last_run.log")
STATES = ("idle", "thinking", "running", "waiting", "done", "failed", "sleeping")

DEFAULT_PREFS = {
    "show_strip": True,            # 总开关：false 时整个底带都不画
    "show_step_text": True,        # 步骤文字
    "show_progress_bar": True,     # 4px 进度条
    "show_count": True,            # 右下角 i/n 计数
    "compact": False,              # 紧凑模式：自动关掉步骤文字
    "sound": True,                 # 音效总开关
    "dnd": False,                  # 勿扰模式：暂停自言自语和光标扑击
    "auto_hide_fullscreen": True,  # 前台全屏应用时自动隐藏避让
    "global_hotkeys": True,        # 全局快捷键（Ctrl+Alt+H/D/P）
}

PREFS_KEYS = tuple(DEFAULT_PREFS.keys())

_TRUTHY = {"true", "1", "yes", "on"}
_FALSY = {"false", "0", "no", "off"}


def _parse_bool(v: str) -> bool:
    lv = v.lower()
    if lv in _TRUTHY:
        return True
    if lv in _FALSY:
        return False
    raise ValueError(f"无法解析布尔值: {v!r}（应为 true/false/1/0/yes/no/on/off）")


def _ensure() -> None:
    os.makedirs(os.path.dirname(STATUS_JSON), exist_ok=True)


def _parse_progress(spec: str) -> dict | None:
    """解析 "2/7" 或 "2/7/29"（cur/total[/percent]）。"""
    if not spec:
        return None
    parts = spec.split("/")
    if len(parts) not in (2, 3):
        raise ValueError(f"--progress 应为 cur/total 或 cur/total/percent，得到 {spec!r}")
    try:
        cur = int(parts[0])
        total = int(parts[1])
        pct = int(parts[2]) if len(parts) == 3 else None
    except ValueError as e:
        raise ValueError(f"--progress 数字解析失败: {spec!r}") from e
    if cur < 0 or total <= 0 or cur > total:
        raise ValueError(f"--progress 越界 cur={cur} total={total}")
    if pct is None:
        pct = round(cur * 100 / total)
    return {"current": cur, "total": total, "percent": pct}


def _write_status_payload(
    state: str,
    msg: str,
    step: str = "",
    prog: dict | None = None,
    action: dict | None = None,
) -> None:
    _ensure()
    payload: dict = {
        "state": state,
        "msg": msg,
        "step": step,
        "progress": prog,
        "updated": time.time(),
    }
    if isinstance(action, dict) and action.get("type") and action.get("target"):
        payload["action"] = {
            "type": str(action["type"]),
            "target": str(action["target"]),
            "label": str(action.get("label", "") or ""),
        }
    tmp = STATUS_JSON + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, STATUS_JSON)


def cmd_set(
    state: str,
    msg: str,
    step: str = "",
    progress: str = "",
    action: dict | None = None,
) -> None:
    if state not in STATES:
        print(f"unknown state: {state}（应为 {STATES}）", file=sys.stderr)
        sys.exit(2)

    prog: dict | None = None
    if progress:
        try:
            prog = _parse_progress(progress)
        except ValueError as e:
            print(str(e), file=sys.stderr)
            sys.exit(2)

    _write_status_payload(state, msg, step, prog, action)

    pieces = [f"state={state}", f"msg={msg!r}"]
    if step:
        pieces.append(f"step={step!r}")
    if prog:
        pieces.append(f"progress={prog['current']}/{prog['total']} ({prog['percent']}%)")
    if action:
        pieces.append(f"action={action['type']}:{action['target']!r}")
    print(f"[pet] {' '.join(pieces)}")


def cmd_run(
    command: list[str],
    title: str = "",
    log_path: str = "",
) -> int:
    """运行外部命令并实时驱动小黑状态；失败时自动保存尾部日志并绑定气泡点击打开。"""
    if not command:
        print("run 需要提供要执行的命令，例如：python pet_ctl.py run -- pytest", file=sys.stderr)
        return 2

    display = title.strip() or " ".join(command)
    if len(display) > 28:
        display = display[:27] + "…"

    start_ts = time.time()
    _write_status_payload("running", f"运行中: {display}", "启动中…", None, None)

    tail_lines: deque[str] = deque(maxlen=200)
    stop_event = threading.Event()

    def _heartbeat() -> None:
        while not stop_event.wait(2.0):
            elapsed = int(time.time() - start_ts)
            _write_status_payload("running", f"运行中: {display}", f"已运行 {elapsed}s", None, None)

    hb = threading.Thread(target=_heartbeat, daemon=True)
    hb.start()

    try:
        proc = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        stop_event.set()
        hb.join(timeout=0.5)
        _write_status_payload(
            "failed",
            f"无法启动: {display}",
            str(exc)[:22],
            None,
            {"type": "copy", "target": str(exc), "label": "复制错误"},
        )
        print(f"[pet] 启动命令失败: {exc}", file=sys.stderr)
        return 127

    log_file = None
    actual_log_path = os.path.abspath(log_path) if log_path else ""
    if actual_log_path:
        try:
            os.makedirs(os.path.dirname(actual_log_path), exist_ok=True)
            log_file = open(actual_log_path, "w", encoding="utf-8", errors="replace")
        except OSError:
            log_file = None

    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            tail_lines.append(line)
            if log_file is not None:
                log_file.write(line)
        rc = proc.wait()
    except KeyboardInterrupt:
        try:
            proc.terminate()
        except Exception:
            pass
        rc = 130
    finally:
        stop_event.set()
        hb.join(timeout=0.5)
        if log_file is not None:
            log_file.close()

    elapsed = time.time() - start_ts
    dur_txt = f"{elapsed:.1f}s"

    if rc == 0:
        action = (
            {"type": "open", "target": actual_log_path, "label": "查看日志"}
            if actual_log_path
            else None
        )
        _write_status_payload("done", f"完成: {display} ({dur_txt})", f"耗时 {dur_txt}", None, action)
    else:
        err_log = actual_log_path or LAST_RUN_LOG
        if not actual_log_path:
            try:
                _ensure()
                with open(err_log, "w", encoding="utf-8") as f:
                    f.write(f"$ {' '.join(command)}\n# exit code: {rc}, elapsed: {dur_txt}\n\n")
                    f.writelines(tail_lines)
            except OSError:
                err_log = ""
        action = (
            {"type": "open", "target": err_log, "label": "查看日志"}
            if err_log
            else None
        )
        _write_status_payload(
            "failed",
            f"失败(exit {rc}): {display}",
            f"点击气泡查看日志 ({dur_txt})",
            None,
            action,
        )
    return rc


def cmd_get() -> None:
    if os.path.exists(STATUS_JSON):
        with open(STATUS_JSON, encoding="utf-8") as f:
            print(f.read(), end="")
    else:
        print("{}")


def cmd_reset() -> None:
    cmd_set("idle", "", "", "", None)


def _load_prefs() -> dict:
    if not os.path.exists(PREFS_JSON):
        return dict(DEFAULT_PREFS)
    try:
        with open(PREFS_JSON, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return dict(DEFAULT_PREFS)
    out = dict(DEFAULT_PREFS)
    for k in PREFS_KEYS:
        if k in d and isinstance(d[k], bool):
            out[k] = d[k]
    return out


def _save_prefs(prefs: dict) -> None:
    _ensure()
    tmp = PREFS_JSON + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(prefs, f, ensure_ascii=False, indent=2)
    os.replace(tmp, PREFS_JSON)


def cmd_prefs(key: str | None = None, value: str | None = None) -> None:
    if key in (None, ""):
        prefs = _load_prefs()
        for k in PREFS_KEYS:
            print(f"  {k} = {prefs[k]}")
        return
    if key == "reset":
        _save_prefs(dict(DEFAULT_PREFS))
        print("[pet] prefs reset to defaults")
        return
    if key not in PREFS_KEYS:
        print(f"未知 pref: {key!r}（应为 {PREFS_KEYS}）", file=sys.stderr)
        sys.exit(2)
    prefs = _load_prefs()
    if value is None:
        print(f"  {key} = {prefs[key]}")
        return
    prefs[key] = _parse_bool(value)
    _save_prefs(prefs)
    print(f"[pet] prefs {key} = {prefs[key]}")


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd == "set":
        _dispatch_set(sys.argv[2:])
    elif cmd == "run":
        rc = _dispatch_run(sys.argv[2:])
        sys.exit(rc)
    elif cmd == "get":
        cmd_get()
    elif cmd in ("reset", "clear"):
        cmd_reset()
    elif cmd == "prefs":
        key = sys.argv[2] if len(sys.argv) > 2 else None
        value = sys.argv[3] if len(sys.argv) > 3 else None
        try:
            cmd_prefs(key, value)
        except ValueError as e:
            print(str(e), file=sys.stderr)
            sys.exit(2)
    else:
        print(__doc__)
        sys.exit(2)


def _dispatch_set(args: list[str]) -> None:
    """set <state> [msg] [--step X] [--progress Y] [--open|--focus|--copy TARGET] [--action-label L]"""
    if not args:
        print("set 需要 state 参数", file=sys.stderr)
        sys.exit(2)
    state = args[0]
    rest = args[1:]

    step = ""
    progress = ""
    action_type = ""
    action_target = ""
    action_label = ""
    msg_tokens: list[str] = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in ("--step", "-s"):
            if i + 1 >= len(rest):
                print("--step 需要参数", file=sys.stderr)
                sys.exit(2)
            step = rest[i + 1]
            i += 2
        elif a in ("--progress", "-p"):
            if i + 1 >= len(rest):
                print("--progress 需要参数", file=sys.stderr)
                sys.exit(2)
            progress = rest[i + 1]
            i += 2
        elif a in ("--open", "--focus", "--copy"):
            if i + 1 >= len(rest):
                print(f"{a} 需要参数", file=sys.stderr)
                sys.exit(2)
            action_type = a[2:]
            action_target = rest[i + 1]
            i += 2
        elif a == "--action-label":
            if i + 1 >= len(rest):
                print("--action-label 需要参数", file=sys.stderr)
                sys.exit(2)
            action_label = rest[i + 1]
            i += 2
        elif a.startswith("--"):
            print(f"未知选项 {a}", file=sys.stderr)
            sys.exit(2)
        else:
            msg_tokens.append(a)
            i += 1
    msg = " ".join(msg_tokens)
    action = (
        {"type": action_type, "target": action_target, "label": action_label}
        if action_type and action_target
        else None
    )
    cmd_set(state, msg, step, progress, action)


def _dispatch_run(args: list[str]) -> int:
    """run [--title X] [--log PATH] [--] <command...>"""
    title = ""
    log_path = ""
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            i += 1
            break
        if a in ("--title", "-t"):
            if i + 1 >= len(args):
                print("--title 需要参数", file=sys.stderr)
                return 2
            title = args[i + 1]
            i += 2
        elif a in ("--log", "-l"):
            if i + 1 >= len(args):
                print("--log 需要参数", file=sys.stderr)
                return 2
            log_path = args[i + 1]
            i += 2
        else:
            break
    command = args[i:]
    return cmd_run(command, title=title, log_path=log_path)


if __name__ == "__main__":
    main()
