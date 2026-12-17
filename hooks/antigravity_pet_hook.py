"""Antigravity lifecycle hook -> Xiaohei Desktop Pet multi-source status bridge.

Reads Antigravity hook JSON payload from stdin, atomically updates Xiaohei's
multi-source status.json (source="antigravity") with clickable actions, and writes
the strict protojson-compatible response to stdout. Strictly fail-open.
"""
from __future__ import annotations

import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from xiaohei.agent_bridge import upsert_source_status  # noqa: E402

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


def _handle_event(payload: dict) -> dict:
    event = str(payload.get("hookEventName", ""))

    if event == "PreInvocation":
        inv = payload.get("invocationNum", 0)
        if inv == 0:
            step = _short(str(payload.get("lastUserInput", "")), 18)
            upsert_source_status("thinking", "Antigravity 思考中…", step=step, source="antigravity")
        return {}

    if event == "PreToolUse":
        tool = payload.get("toolCall") or {}
        name = str(tool.get("name", ""))
        args = tool.get("args") or {}
        if name == "ask_question":
            upsert_source_status(
                "waiting",
                "等你拍板啦~",
                step="点击气泡切回 Antigravity",
                action={"type": "focus", "target": "Antigravity", "label": "切回 Antigravity"},
                source="antigravity",
            )
        else:
            label = TOOL_LABELS.get(name, f"调用 {name}" if name else "执行工具中")
            if name == "run_command" and isinstance(args, dict) and args.get("toolSummary"):
                label = _short(str(args["toolSummary"]), 18)
            elif name == "update_focus" and isinstance(args, dict) and args.get("focus"):
                label = _short(str(args["focus"]), 18)
            upsert_source_status("running", "Antigravity 干活中", step=label, source="antigravity")
        return {"decision": "allow"}

    if event == "Stop":
        reason = str(payload.get("terminationReason", ""))
        err = str(payload.get("error", "")).strip()
        if err or reason == "ERROR":
            detail = err or reason
            upsert_source_status(
                "failed",
                "Antigravity 遇到报错",
                step=_short(detail, 18),
                action={"type": "copy", "target": detail, "label": "复制报错"},
                source="antigravity",
            )
        elif reason == "USER_CANCELED":
            upsert_source_status("idle", "", source="antigravity")
        else:
            upsert_source_status(
                "done",
                "Antigravity 搞定啦！",
                step="点击气泡切回查看",
                action={"type": "focus", "target": "Antigravity", "label": "切回 Antigravity"},
                source="antigravity",
            )
        return {"decision": ""}

    return {}


def _read_stdin_utf8() -> str:
    """强制以 UTF-8 读取 stdin，避免中文 Windows 默认 GBK(cp936) 导致乱码。"""
    buf = getattr(sys.stdin, "buffer", None)
    if buf is not None:
        data = buf.read()
        if isinstance(data, (bytes, bytearray)):
            try:
                return data.decode("utf-8-sig")
            except UnicodeDecodeError:
                return data.decode("gbk", errors="replace")
        return str(data)
    return sys.stdin.read()


def _write_stdout_utf8(text: str) -> None:
    buf = getattr(sys.stdout, "buffer", None)
    if buf is not None:
        buf.write(text.encode("utf-8"))
        buf.flush()
    else:
        sys.stdout.write(text)
        sys.stdout.flush()


def main() -> None:
    raw = ""
    try:
        raw = _read_stdin_utf8()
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

    _write_stdout_utf8(json.dumps(resp, ensure_ascii=False))


if __name__ == "__main__":
    main()
