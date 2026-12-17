"""宠物状态桥 CLI（支持多源 Agent 隔离、可点击动作、命令托管、事件历史与 Hook 一键安装）。

用法：
    python pet_ctl.py set <state> [msg] [--source <来源>] [--step "<子步骤>"] [--progress <cur>/<total>]
                          [--open <路径或URL> | --focus <窗口标题> | --copy <文本> | --code <文件:行号> | --rerun <命令>]
                          [--action-label "<提示标签>"]
    python pet_ctl.py run [--source <来源>] [--title "<任务名>"] [--log <日志路径>] -- <命令...>
    python pet_ctl.py get
    python pet_ctl.py events [--limit 10]
    python pet_ctl.py reset [--source <来源>]
    python pet_ctl.py install-hooks [--target claude|antigravity|all]
    python pet_ctl.py prefs [key] [true|false]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from collections import deque

from xiaohei.agent_bridge import (
    read_agent_snapshot,
    read_events,
    upsert_source_status,
)
from xiaohei.config import DEFAULT_PREFS as _APP_DEFAULT_PREFS, PREFS_JSON, STATES, STATUS_JSON, USER_PET_DIR
from xiaohei.storage import read_prefs as _storage_read_prefs, write_prefs as _storage_write_prefs

LAST_RUN_LOG = os.path.join(USER_PET_DIR, "last_run.log")

DEFAULT_PREFS = {k: v for k, v in _APP_DEFAULT_PREFS.items() if isinstance(v, bool)}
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
    os.makedirs(USER_PET_DIR, exist_ok=True)


def _parse_progress(spec: str) -> dict | None:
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


def cmd_set(
    state: str,
    msg: str,
    step: str = "",
    progress: str = "",
    action: dict | None = None,
    source: str = "default",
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

    upsert_source_status(state, msg, step, prog, action, source=source)

    pieces = [f"source={source}", f"state={state}", f"msg={msg!r}"]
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
    source: str = "cli",
) -> int:
    """运行外部命令并实时驱动小黑状态；失败时保存日志并绑定一键重跑/查看日志动作。"""
    if not command:
        print("run 需要提供要执行的命令，例如：python pet_ctl.py run -- pytest", file=sys.stderr)
        return 2

    display = title.strip() or " ".join(command)
    if len(display) > 28:
        display = display[:27] + "…"

    start_ts = time.time()
    cwd = os.getcwd()
    upsert_source_status("running", f"运行中: {display}", "启动中…", None, None, source=source)

    tail_lines: deque[str] = deque(maxlen=200)
    stop_event = threading.Event()

    def _heartbeat() -> None:
        while not stop_event.wait(2.0):
            elapsed = int(time.time() - start_ts)
            upsert_source_status("running", f"运行中: {display}", f"已运行 {elapsed}s", None, None, source=source, record_event=False)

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
        upsert_source_status(
            "failed",
            f"无法启动: {display}",
            str(exc)[:22],
            None,
            {"type": "copy", "target": str(exc), "label": "复制错误"},
            source=source,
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
        upsert_source_status("done", f"完成: {display} ({dur_txt})", f"耗时 {dur_txt}", None, action, source=source)
    else:
        err_log = actual_log_path or LAST_RUN_LOG
        if not actual_log_path:
            try:
                _ensure()
                with open(err_log, "w", encoding="utf-8") as f:
                    f.write(f"$ {' '.join(command)}\n# cwd: {cwd}\n# exit code: {rc}, elapsed: {dur_txt}\n\n")
                    f.writelines(tail_lines)
            except OSError:
                err_log = ""
        action = (
            {"type": "open", "target": err_log, "label": "查看日志"}
            if err_log
            else {"type": "rerun", "target": " ".join(command), "cwd": cwd, "label": "一键重跑"}
        )
        upsert_source_status(
            "failed",
            f"失败(exit {rc}): {display}",
            f"点击气泡查看日志 ({dur_txt})",
            None,
            action,
            source=source,
        )
    return rc


def cmd_get() -> None:
    snap = read_agent_snapshot()
    print(json.dumps(snap, ensure_ascii=False, indent=2))


def cmd_events(limit: int = 10) -> None:
    events = read_events(limit=limit)
    if not events:
        print("(暂无 Agent 事件记录)")
        return
    for ev in events:
        t_str = time.strftime("%H:%M:%S", time.localtime(float(ev.get("ts", 0) or 0)))
        src = ev.get("source", "default")
        st = ev.get("state", "idle")
        msg = ev.get("msg", "")
        act = ev.get("action")
        act_hint = f" [{act['type']}:{act.get('label') or act['target']}]" if isinstance(act, dict) else ""
        print(f"  {t_str} [{src}] ({st}) {msg}{act_hint}")


def cmd_reset(source: str = "default") -> None:
    upsert_source_status("idle", "", "", None, None, source=source, record_event=False)
    print(f"[pet] reset source={source}")


def _format_py_command(py_exe: str, script_path: str) -> str:
    py = f'"{py_exe}"' if (" " in py_exe and not py_exe.startswith('"')) else py_exe
    return f'{py} "{os.path.abspath(script_path)}"'


def install_claude_hooks(settings_path: str, hook_script: str, py_exe: str = "python") -> str:
    """安全合并 Claude Code Hook 配置到目标 settings.json（幂等，不覆盖已有 Hook）。"""
    os.makedirs(os.path.dirname(os.path.abspath(settings_path)), exist_ok=True)
    data: dict = {}
    if os.path.isfile(settings_path):
        try:
            with open(settings_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    hooks = data.get("hooks")
    if not isinstance(hooks, dict):
        hooks = {}
        data["hooks"] = hooks
    cmd_str = _format_py_command(py_exe, hook_script)
    for ev_name, matcher in (
        ("UserPromptSubmit", None),
        ("PreToolUse", "*"),
        ("Notification", None),
        ("Stop", None),
    ):
        entries = hooks.get(ev_name)
        if not isinstance(entries, list):
            entries = []
            hooks[ev_name] = entries
        already = any(
            isinstance(e, dict)
            and any(
                isinstance(h, dict) and "claude_code_pet_hook.py" in str(h.get("command", ""))
                for h in (e.get("hooks") or [])
            )
            for e in entries
        )
        if not already:
            entry: dict = {"hooks": [{"type": "command", "command": cmd_str}]}
            if matcher:
                entry["matcher"] = matcher
            entries.append(entry)
    tmp = settings_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, settings_path)
    return settings_path


def install_antigravity_hooks(hooks_path: str, hook_script: str, py_exe: str = "python") -> str:
    """安全合并 Antigravity Hook 配置到目标 hooks.json（幂等，不覆盖已有其他分组）。"""
    os.makedirs(os.path.dirname(os.path.abspath(hooks_path)), exist_ok=True)
    data: dict = {}
    if os.path.isfile(hooks_path):
        try:
            with open(hooks_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    cmd_str = _format_py_command(py_exe, hook_script)
    data["xiaohei-pet"] = {
        "PreInvocation": [{"type": "command", "command": cmd_str, "timeout": 5}],
        "PreToolUse": [
            {
                "matcher": "*",
                "hooks": [{"type": "command", "command": cmd_str, "timeout": 5}],
            }
        ],
        "Stop": [{"type": "command", "command": cmd_str, "timeout": 5}],
    }
    tmp = hooks_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, hooks_path)
    return hooks_path


def _load_prefs() -> dict:
    return _storage_read_prefs()


def _save_prefs(prefs: dict) -> None:
    _storage_write_prefs(prefs)


def cmd_prefs(key: str | None = None, value: str | None = None) -> None:
    if key in (None, ""):
        prefs = _load_prefs()
        for k in PREFS_KEYS:
            print(f"  {k} = {prefs[k]}")
        return
    if key == "reset":
        prefs = _load_prefs()
        prefs.update(DEFAULT_PREFS)
        _save_prefs(prefs)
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


def _dispatch_set(args: list[str]) -> None:
    if not args:
        print("set 需要 state 参数", file=sys.stderr)
        sys.exit(2)
    state = args[0]
    rest = args[1:]
    step = ""
    progress = ""
    source = "default"
    action_type = ""
    action_target = ""
    action_label = ""
    msg_tokens: list[str] = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in ("--step", "-s") and i + 1 < len(rest):
            step = rest[i + 1]
            i += 2
        elif a in ("--progress", "-p") and i + 1 < len(rest):
            progress = rest[i + 1]
            i += 2
        elif a in ("--source", "--from") and i + 1 < len(rest):
            source = rest[i + 1]
            i += 2
        elif a in ("--open", "--focus", "--copy", "--code", "--rerun") and i + 1 < len(rest):
            action_type = a[2:]
            action_target = rest[i + 1]
            i += 2
        elif a == "--action-label" and i + 1 < len(rest):
            action_label = rest[i + 1]
            i += 2
        elif a.startswith("--"):
            print(f"未知选项或缺少参数: {a}", file=sys.stderr)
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
    cmd_set(state, msg, step, progress, action, source=source)


def _dispatch_run(args: list[str]) -> int:
    title = ""
    log_path = ""
    source = "cli"
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            i += 1
            break
        if a in ("--title", "-t") and i + 1 < len(args):
            title = args[i + 1]
            i += 2
        elif a in ("--log", "-l") and i + 1 < len(args):
            log_path = args[i + 1]
            i += 2
        elif a in ("--source", "--from") and i + 1 < len(args):
            source = args[i + 1]
            i += 2
        else:
            break
    return cmd_run(args[i:], title=title, log_path=log_path, source=source)


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd == "set":
        _dispatch_set(sys.argv[2:])
    elif cmd == "run":
        sys.exit(_dispatch_run(sys.argv[2:]))
    elif cmd == "get":
        cmd_get()
    elif cmd == "events":
        limit = 10
        if len(sys.argv) >= 4 and sys.argv[2] in ("--limit", "-n"):
            limit = int(sys.argv[3])
        cmd_events(limit=limit)
    elif cmd in ("reset", "clear"):
        src = "default"
        if len(sys.argv) >= 4 and sys.argv[2] == "--source":
            src = sys.argv[3]
        cmd_reset(source=src)
    elif cmd == "install-hooks":
        target = "claude"
        rest = sys.argv[2:]
        if len(rest) >= 2 and rest[0] in ("--target", "-t"):
            target = rest[1].strip().lower()
        elif len(rest) == 1 and not rest[0].startswith("-"):
            target = rest[0].strip().lower()
        elif rest:
            print("用法: python pet_ctl.py install-hooks [--target claude|antigravity|all]", file=sys.stderr)
            sys.exit(2)
        if target not in ("claude", "antigravity", "all"):
            print(f"未知 target: {target!r}（应为 claude / antigravity / all）", file=sys.stderr)
            sys.exit(2)
        root = os.path.dirname(os.path.abspath(__file__))
        home = os.path.expanduser("~")
        if target in ("claude", "all"):
            claude_settings = os.path.join(home, ".claude", "settings.json")
            out = install_claude_hooks(claude_settings, os.path.join(root, "hooks", "claude_code_pet_hook.py"))
            print(f"[pet] Claude Code hooks 已安装到: {out}")
        if target in ("antigravity", "all"):
            ag_hooks = os.path.join(home, ".gemini", "config", "hooks.json")
            out = install_antigravity_hooks(ag_hooks, os.path.join(root, "hooks", "antigravity_pet_hook.py"))
            print(f"[pet] Antigravity hooks 已安装到: {out}")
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


if __name__ == "__main__":
    main()
