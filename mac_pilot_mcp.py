#!/usr/bin/env python3
"""
mac-pilot MCP server — exposes mac-pilot as Model Context Protocol tools.

Zero-dependency (Python stdlib only): a minimal stdio JSON-RPC 2.0 transport
that Claude Desktop / Cursor / Windsurf / ChatGPT can connect to directly.
No `pip install mcp`, no SDK, no background polling — one-shot commands.

Tools exposed: pos, move, click, rclick, type, screenshot.
"""
import base64
import json
import sys
from pathlib import Path

# Allow importing mac_pilot.py from this same directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mac_pilot  # noqa: E402

SERVER_NAME = "mac-pilot"
SERVER_VERSION = "0.2.0"
PROTOCOL_VERSION = "2024-11-05"  # baseline version every MCP client speaks

TOOLS = [
    {
        "name": "pos",
        "description": "Get the current mouse cursor position in screen points. Returns 'x y'.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "move",
        "description": "Move the mouse cursor to the given (x, y) screen coordinates (points).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "X coordinate in points"},
                "y": {"type": "integer", "description": "Y coordinate in points"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "click",
        "description": "Left-click at the given (x, y) screen coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "X coordinate in points"},
                "y": {"type": "integer", "description": "Y coordinate in points"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "rclick",
        "description": "Right-click at the given (x, y) screen coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "X coordinate in points"},
                "y": {"type": "integer", "description": "Y coordinate in points"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "type",
        "description": "Type text into the currently focused field (respects keyboard layout).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to type"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "screenshot",
        "description": "Take a silent PNG screenshot of the screen and return it as an image "
                       "(plus the saved file path).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Optional output file path"},
            },
        },
    },
]


def _text_result(text):
    return {"content": [{"type": "text", "text": text}]}


def _call_tool(name, args):
    if name == "pos":
        p = mac_pilot.get_pos()
        return _text_result(f"{p[0]} {p[1]}")
    if name == "move":
        mac_pilot.move(int(args["x"]), int(args["y"]))
        return _text_result(f"Moved to {args['x']}, {args['y']}")
    if name == "click":
        mac_pilot.click(int(args["x"]), int(args["y"]))
        return _text_result(f"Clicked {args['x']}, {args['y']}")
    if name == "rclick":
        mac_pilot.rclick(int(args["x"]), int(args["y"]))
        return _text_result(f"Right-clicked {args['x']}, {args['y']}")
    if name == "type":
        mac_pilot.type_text(args["text"])
        return _text_result(f"Typed: {args['text']}")
    if name == "screenshot":
        path = mac_pilot.screenshot(args.get("path"))
        data = base64.b64encode(Path(path).read_bytes()).decode()
        return {
            "content": [
                {"type": "image", "data": data, "mimeType": "image/png"},
                {"type": "text", "text": f"Screenshot saved to {path}"},
            ]
        }
    raise ValueError(f"Unknown tool: {name}")


def _handle(msg):
    method = msg.get("method")
    msg_id = msg.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            params = msg.get("params", {})
            result = _call_tool(params["name"], params.get("arguments", {}))
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        except Exception as e:  # surface tool errors to the client
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32000, "message": str(e)},
            }

    # Notifications (no id) -> no response. Unknown requests -> method-not-found.
    if msg_id is not None:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    return None


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = _handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
