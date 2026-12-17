"""小黑桌面宠物极简 MCP Server（零外部依赖，JSON-RPC 2.0 over stdio）。

任何支持 MCP 的客户端（Claude Desktop / Cursor / Antigravity / Windsurf 等）
均可直接配置运行 `python pet_mcp.py`，让 AI Agent 通过工具直接驱动小黑状态、
汇报进度、发送可点击通知气泡，或读取最近事件收件箱。
"""
from __future__ import annotations

import json
import sys
from typing import Any, Optional

from xiaohei.agent_bridge import (
    read_agent_snapshot,
    read_events,
    upsert_source_status,
)

SERVER_INFO = {
    "name": "xiaohei-desktop-pet",
    "version": "2.0.0",
}

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "pet_set_status",
        "description": "更新小黑桌面宠物的 Agent 状态、步骤与进度条（支持多源并行不互相覆盖）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "state": {
                    "type": "string",
                    "enum": ["idle", "thinking", "running", "waiting", "done", "failed"],
                    "description": "当前任务状态",
                },
                "msg": {"type": "string", "description": "头顶气泡展示文案"},
                "step": {"type": "string", "description": "底部状态带子步骤描述"},
                "source": {"type": "string", "description": "来源标识（默认 mcp，如 claude_code / cursor / antigravity）"},
                "current": {"type": "integer", "description": "进度当前值（可选）"},
                "total": {"type": "integer", "description": "进度总值（可选）"},
                "action_type": {
                    "type": "string",
                    "enum": ["open", "focus", "copy", "code", "rerun"],
                    "description": "可选：点击气泡触发的快捷动作类型",
                },
                "action_target": {"type": "string", "description": "快捷动作目标（路径/URL/窗口标题/文本/file:line/命令）"},
                "action_label": {"type": "string", "description": "快捷动作提示标签"},
            },
            "required": ["state"],
        },
    },
    {
        "name": "pet_notify",
        "description": "向小黑发送一条带可点击跳转动作的通知气泡（适合任务完成、需要审批或报错提醒）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "msg": {"type": "string", "description": "通知文案"},
                "level": {
                    "type": "string",
                    "enum": ["done", "waiting", "failed"],
                    "description": "通知级别（默认 done）",
                },
                "source": {"type": "string", "description": "来源标识（默认 mcp）"},
                "action_type": {"type": "string", "enum": ["open", "focus", "copy", "code", "rerun"]},
                "action_target": {"type": "string"},
                "action_label": {"type": "string"},
            },
            "required": ["msg"],
        },
    },
    {
        "name": "pet_clear_source",
        "description": "清空指定 Agent 来源的活跃状态，让小黑回到待命或切换到其他活跃任务。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "要清空的来源标识（默认 mcp）"},
            },
        },
    },
    {
        "name": "pet_get_events",
        "description": "读取小黑当前活跃 Agent 快照以及最近的通知收件箱事件列表。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "返回事件条数上限（默认 10）"},
            },
        },
    },
]


def _safe_int(val: Any, default: Optional[int] = None) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "pet_set_status":
        state = str(args.get("state", "idle"))
        msg = str(args.get("msg", "") or "")
        step = str(args.get("step", "") or "")
        source = str(args.get("source", "mcp") or "mcp")
        progress = None
        if args.get("total") is not None:
            total = _safe_int(args.get("total"))
            cur = _safe_int(args.get("current"), 0)
            if total is None or cur is None:
                return {"isError": True, "content": [{"type": "text", "text": "Invalid integer for current/total"}]}
            if total > 0:
                cur = max(0, cur)
                progress = {"current": min(cur, total), "total": total, "percent": round(min(cur, total) * 100 / total)}
        action = None
        if args.get("action_type") and args.get("action_target"):
            action = {
                "type": str(args["action_type"]),
                "target": str(args["action_target"]),
                "label": str(args.get("action_label", "") or ""),
            }
        payload = upsert_source_status(state, msg, step, progress, action, source=source)
        return {
            "content": [{"type": "text", "text": json.dumps({"ok": True, "primary": payload["source"], "state": payload["state"], "active_count": payload["active_count"]}, ensure_ascii=False)}],
        }

    if name == "pet_notify":
        level = str(args.get("level", "done") or "done")
        if level not in ("done", "waiting", "failed"):
            level = "done"
        msg = str(args.get("msg", "") or "")
        source = str(args.get("source", "mcp") or "mcp")
        action = None
        if args.get("action_type") and args.get("action_target"):
            action = {
                "type": str(args["action_type"]),
                "target": str(args["action_target"]),
                "label": str(args.get("action_label", "") or ""),
            }
        payload = upsert_source_status(level, msg, "", None, action, source=source)
        return {
            "content": [{"type": "text", "text": json.dumps({"ok": True, "state": payload["state"], "source": source}, ensure_ascii=False)}],
        }

    if name == "pet_clear_source":
        source = str(args.get("source", "mcp") or "mcp")
        payload = upsert_source_status("idle", "", "", None, None, source=source, record_event=False)
        return {
            "content": [{"type": "text", "text": json.dumps({"ok": True, "active_count": payload["active_count"]}, ensure_ascii=False)}],
        }

    if name == "pet_get_events":
        parsed_limit = _safe_int(args.get("limit"), 10)
        if parsed_limit is None:
            return {"isError": True, "content": [{"type": "text", "text": "Invalid integer for limit"}]}
        limit = max(1, min(25, parsed_limit))
        snap = read_agent_snapshot()
        events = read_events(limit=limit)
        return {
            "content": [{"type": "text", "text": json.dumps({"active_sources": snap["active_sources"], "primary_state": snap["state"], "events": events}, ensure_ascii=False)}],
        }

    return {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}


def handle_rpc_request(req: dict[str, Any]) -> Optional[dict[str, Any]]:
    """处理单条 JSON-RPC 2.0 请求；通知消息（无 id）返回 None。"""
    method = str(req.get("method", ""))
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }
    elif method in ("notifications/initialized", "initialized"):
        return None
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        tname = str(params.get("name", ""))
        targs = params.get("arguments") or {}
        if not isinstance(targs, dict):
            targs = {}
        result = _call_tool(tname, targs)
    else:
        if req_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    if req_id is None:
        return None
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def main() -> None:
    if hasattr(sys.stdin, "reconfigure"):
        try:
            sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req_id = None
        try:
            req = json.loads(line)
            if not isinstance(req, dict):
                continue
            req_id = req.get("id")
            resp = handle_rpc_request(req)
        except Exception as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": str(exc)},
            }
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
