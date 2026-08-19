# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

mac-pilot is a zero-dependency, cross-platform automation tool for AI agents: mouse move/click, keyboard typing, and screenshots. It is the alternative to Anthropic's Docker+VNC Computer Use container, targeting the case where that setup pegs CPU/battery on Intel MacBooks. The entire project is three Python stdlib files — no pip dependencies, no build step.

- `mac_pilot.py` — the core engine and CLI. Talks directly to native OS APIs via `ctypes`/`subprocess`. No third-party imports.
- `mac_pilot_mcp.py` — an MCP server that wraps `mac_pilot.py`'s functions as MCP tools, implementing a minimal stdio JSON-RPC 2.0 transport by hand (no `mcp` SDK).
- `setup.py` — legacy setuptools shim (kept instead of `pyproject.toml`'s PEP 621 table specifically so `pip install` still works on old setuptools, e.g. pre-61, on the throttled Intel Macs this project targets).
- `install.sh` — the no-pip install path: copies the two `.py` files to `~/.local/lib/mac-pilot` and writes bash wrapper scripts (`mac-pilot`, `mac-pilot-mcp`) into `~/.local/bin`.

## Architecture

```
AI Agent → mac_pilot.py CLI → platform backend → native OS calls
                                                    (0% idle CPU, one-shot, exits immediately)
```

`mac_pilot.py` is organized as platform backends selected once at import time via `sys.platform`, each implementing the same six-function interface: `get_pos`, `move`, `click`, `rclick`, `type_text`, `screenshot`. A CLI router (`main()`) at the bottom dispatches `sys.argv` to whichever backend got bound at import time. There are no classes — just module-level functions swapped in per platform.

- **darwin** (tested): `ctypes.CDLL` loads `CoreGraphics` directly and calls `CGEventCreateMouseEvent`/`CGEventPost`/`CGWarpMouseCursorPosition` for mouse control; `osascript`/System Events for keystrokes; `screencapture -x` for screenshots.
- **linux** (implemented, untested): `libX11`/`libXtst` via `ctypes` (XTest extension) for mouse/keyboard; shells out to `import`/`scrot`/`gnome-screenshot` (first one found) for screenshots.
- **windows** (implemented, untested): `ctypes.windll.user32` for mouse; `SendInput` with `KEYEVENTF_UNICODE` for keyboard (no keycode mapping needed); PowerShell + `System.Drawing` for screenshots.
- **unknown**: all functions raise `RuntimeError`.

`mac_pilot_mcp.py` imports `mac_pilot` and exposes each backend function as an MCP tool (`pos`, `move`, `click`, `rclick`, `type`, `screenshot`). It reads JSON-RPC requests line-by-line from stdin and writes responses to stdout (`initialize`, `ping`, `tools/list`, `tools/call`). `screenshot` is the one tool that returns an image: it base64-encodes the PNG into the MCP `image` content block.

When adding a new capability, it needs to be implemented identically across all three platform backends in `mac_pilot.py`, then wired into both the CLI router (`main()`) and the MCP tool table (`TOOLS` + `_call_tool` in `mac_pilot_mcp.py`).

## Running / testing

There is no test suite and no linter/build config in this repo. To exercise changes manually:

```bash
# Run the CLI directly against the checkout (no install needed)
python3 mac_pilot.py pos
python3 mac_pilot.py move 500 300
python3 mac_pilot.py click 100 200
python3 mac_pilot.py type "hello"
python3 mac_pilot.py screenshot /tmp/test.png

# Run the MCP server directly, feeding it JSON-RPC over stdin
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python3 mac_pilot_mcp.py

# Full install path (macOS only; install.sh exits non-zero elsewhere)
bash install.sh

# Editable/dev install via pip (works cross-platform since setup.py has no OS check)
pip install .
```

macOS mouse/keyboard control (`click`/`type`) silently no-ops without granting the Terminal app Accessibility permission (System Settings → Privacy & Security → Accessibility).

## Conventions

- Zero third-party dependencies is a hard constraint for both `mac_pilot.py` and `mac_pilot_mcp.py` — stdlib only (`ctypes`, `subprocess`, `json`, `base64`, `pathlib`). Don't add a `requirements.txt` or reach for `pip`-installed packages (e.g. `pyautogui`, official `mcp` SDK) inside these two files.
- Commands are one-shot: each CLI invocation does its work and exits immediately. Don't introduce background polling or long-running loops — that's the exact CPU/battery cost this project exists to avoid.
- The README mixes English and Croatian (Hrvatski) in places (installation notes, roadmap); this reflects the maintainer's actual notes and isn't a bug to "fix" by translating unless asked.
