"""Antigravity lifecycle hook -> Xiaohei Desktop Pet status bridge.

Reads Antigravity hook JSON payload from stdin, atomically updates Xiaohei's
status.json, and writes the strict protojson-compatible response to stdout.
Zero third-party dependencies, ultra-fast (<50ms), and strictly fail-open.
"""
from __future__ import annotations

import json
import os
import sys
import time

USER_PET_DIR = os.environ.get(
    "XIAOHEI_PET_DIR",
    os.path.join(os.path.expanduser("~"), ".workbuddy", "pet"),
)
STATUS_JSON = os.path.join(USER_PET_DIR, "status.json")

TOOL_LABELS = {
    "run_command": "执行终端命令",
    "read_file": "读取文件内容",
    "write_file": "写入新文件",
    "edit_file": "编辑代码文件",
    "search_web": "联网搜索资料",
    "invoke_subagent": "子代理协作中",
    "run_workflow": "执行多步工作流",
    "ask_question": "等待你做决定",
    "update_steps": "更新任务进度",
    "update_focus": "切换当前焦点",
}


def _short(text: str, limit: int = 16) -> str:
    clean = " ".join((text or "").strip().splitlines()).strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1] + "…"


def _write_status(state: str, msg: str = "", step: str = "", progress: dict | None = None) -> None:
    os.makedirs(os.path.dirname(STATUS_JSON), exist_ok=True)
    payload = {
        "state": state,
        "msg": msg,
        "step": step,
        "progress": progress,
        "updated": time.time(),
    }
    tmp = f"{STATUS_JSON}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, STATUS_JSON)


def _handle_event(payload: dict) -> dict:
    event = str(payload.get("hookEventName", ""))

    if event == "PreInvocation":
        inv = payload.get("invocationNum", 0)
        if inv == 0:
            step = _short(str(payload.get("lastUserInput", "")), 18)
            _write_status("thinking", "Antigravity 思考中…", step=step)
        return {}

    if event == "PreToolUse":
        tool = payload.get("toolCall") or {}
        name = str(tool.get("name", ""))
        args = tool.get("args") or {}
        if name == "ask_question":
            _write_status("waiting", "等你拍板啦~", step="请回答问题")
        else:
            label = TOOL_LABELS.get(name, f"调用 {name}" if name else "执行工具中")
            if name == "run_command" and isinstance(args, dict) and args.get("toolSummary"):
                label = _short(str(args["toolSummary"]), 18)
            elif name == "update_focus" and isinstance(args, dict) and args.get("focus"):
                label = _short(str(args["focus"]), 18)
            _write_status("running", "Antigravity 干活中", step=label)
        return {"decision": "allow"}

    if event == "Stop":
        reason = str(payload.get("terminationReason", ""))
        err = str(payload.get("error", "")).strip()
        if err or reason == "ERROR":
            _write_status("failed", "Antigravity 遇到报错", step=_short(err or reason, 18))
        elif reason == "USER_CANCELED":
            _write_status("idle", "")
        else:
            _write_status("done", "Antigravity 搞定啦！")
        return {"decision": ""}

    return {}


def main() -> None:
    raw = ""
    try:
        raw = sys.stdin.read()
    except Exception:
        pass

    payload: dict = {}
    if raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                payload = parsed
        except Exception:
            pass

    event = str(payload.get("hookEventName", ""))
    fallback = {"decision": ""} if event == "Stop" else ({"decision": "allow"} if event == "PreToolUse" else {})
    try:
        resp = _handle_event(payload)
    except Exception:
        resp = fallback

    sys.stdout.write(json.dumps(resp, ensure_ascii=False))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
