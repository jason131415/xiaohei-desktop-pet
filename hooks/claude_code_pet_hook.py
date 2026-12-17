"""Claude Code lifecycle hook -> Xiaohei Desktop Pet multi-source status bridge.

Reads Claude Code hook JSON payload from stdin, updates Xiaohei's multi-source
status.json (source="claude_code") and events.json, and exits 0 (strictly fail-open).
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
    "Bash": "执行终端命令",
    "Read": "读取代码文件",
    "Edit": "修改代码文件",
    "Write": "写入新文件",
    "Glob": "搜索项目文件",
    "Grep": "检索代码内容",
    "WebFetch": "抓取网页资料",
    "WebSearch": "联网搜索资料",
    "Task": "调度子代理任务",
    "AskUserQuestion": "等待你确认",
}


def _short(text: str, limit: int = 18) -> str:
    clean = " ".join((text or "").strip().splitlines()).strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1] + "…"


def _focus_target() -> str:
    return os.environ.get("XIAOHEI_CLAUDE_WINDOW", "Claude").strip() or "Claude"


def handle_claude_event(payload: dict) -> dict:
    event = str(payload.get("hook_event_name") or payload.get("hookEventName") or "").strip()

    if event == "UserPromptSubmit":
        prompt = _short(str(payload.get("prompt", "") or ""), 18)
        upsert_source_status(
            "thinking",
            "Claude Code 思考中…",
            step=prompt,
            source="claude_code",
        )
        return {}

    if event == "PreToolUse":
        tool_name = str(payload.get("tool_name", "") or "")
        tool_input = payload.get("tool_input") or {}
        if tool_name == "AskUserQuestion":
            upsert_source_status(
                "waiting",
                "Claude 等你拍板啦~",
                step="点击气泡切回终端",
                action={"type": "focus", "target": _focus_target(), "label": "切回 Claude"},
                source="claude_code",
            )
        else:
            label = TOOL_LABELS.get(tool_name, f"调用 {tool_name}" if tool_name else "执行工具中")
            if tool_name == "Bash" and isinstance(tool_input, dict) and tool_input.get("description"):
                label = _short(str(tool_input["description"]), 18)
            elif tool_name in ("Edit", "Write", "Read") and isinstance(tool_input, dict) and tool_input.get("file_path"):
                label = _short(os.path.basename(str(tool_input["file_path"])), 18)
            upsert_source_status(
                "running",
                "Claude Code 干活中",
                step=label,
                source="claude_code",
            )
        return {}

    if event == "Notification":
        msg = _short(str(payload.get("message") or payload.get("title") or "Claude 需要你的确认"), 26)
        upsert_source_status(
            "waiting",
            msg,
            step="点击气泡切回窗口",
            action={"type": "focus", "target": _focus_target(), "label": "切回 Claude"},
            source="claude_code",
        )
        return {}

    if event in ("Stop", "SubagentStop"):
        err = str(payload.get("error", "") or "").strip()
        if err:
            upsert_source_status(
                "failed",
                "Claude Code 遇到报错",
                step=_short(err, 18),
                action={"type": "copy", "target": err, "label": "复制报错"},
                source="claude_code",
            )
        else:
            label = "Claude 子任务完成" if event == "SubagentStop" else "Claude Code 搞定啦！"
            upsert_source_status(
                "done",
                label,
                step="点击气泡切回查看",
                action={"type": "focus", "target": _focus_target(), "label": "切回 Claude"},
                source="claude_code",
            )
        return {}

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
    try:
        resp = handle_claude_event(payload)
    except Exception:
        resp = {}
    if resp:
        _write_stdout_utf8(json.dumps(resp, ensure_ascii=False))


if __name__ == "__main__":
    main()
