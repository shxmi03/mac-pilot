#!/usr/bin/env python3
"""
mac-pilot: Zero-dependency cross-platform automation for AI agents.

Pure Python stdlib (ctypes + subprocess) — no pip installs, no Docker, no SDK.
Talks directly to the OS's native C frameworks and fires one-shot commands that
exit immediately (0% idle CPU).

Platforms:
    darwin   — CoreGraphics (tested)
    linux    — X11 + XTest (implemented, untested on this machine)
    windows  — user32 (implemented, untested on this machine)

Commands:
    mac-pilot pos                       # current mouse position (x y)
    mac-pilot move <x> <y>              # warp cursor
    mac-pilot click <x> <y>             # left click
    mac-pilot rclick <x> <y>            # right click
    mac-pilot type "text"               # type text
    mac-pilot screenshot [path]         # silent PNG screenshot
"""
import ctypes
import ctypes.util
import subprocess
import sys
import time

PLATFORM = (
    "darwin" if sys.platform == "darwin" else
    "linux" if sys.platform.startswith("linux") else
    "windows" if sys.platform in ("win32", "cygwin") else
    "unknown"
)


# ===========================================================================
# macOS backend — CoreGraphics via ctypes
# ===========================================================================
if PLATFORM == "darwin":

    def _load_framework(name):
        path = ctypes.util.find_library(name) or (
            "/System/Library/Frameworks/{}.framework/{}".format(name, name)
        )
        return ctypes.CDLL(path)

    _CG = _load_framework("CoreGraphics")

    class _CGPoint(ctypes.Structure):
        _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

    _CG.CGEventCreate.argtypes = [ctypes.c_void_p]
    _CG.CGEventCreate.restype = ctypes.c_void_p
    _CG.CGEventGetLocation.argtypes = [ctypes.c_void_p]
    _CG.CGEventGetLocation.restype = _CGPoint
    _CG.CGEventCreateMouseEvent.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, _CGPoint, ctypes.c_uint32,
    ]
    _CG.CGEventCreateMouseEvent.restype = ctypes.c_void_p
    _CG.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
    _CG.CGEventPost.restype = None
    _CG.CGWarpMouseCursorPosition.argtypes = [_CGPoint]
    _CG.CGWarpMouseCursorPosition.restype = None
    _CG.CFRelease.argtypes = [ctypes.c_void_p]
    _CG.CFRelease.restype = None

    _kCGHIDEventTap = 0
    _kCGEventLeftMouseDown, _kCGEventLeftMouseUp = 1, 2
    _kCGEventRightMouseDown, _kCGEventRightMouseUp = 3, 4
    _kCGMouseButtonLeft, _kCGMouseButtonRight = 0, 1

    def get_pos():
        ev = _CG.CGEventCreate(None)
        if not ev:
            return None
        try:
            loc = _CG.CGEventGetLocation(ev)
            return (loc.x, loc.y)
        finally:
            _CG.CFRelease(ev)

    def move(x, y):
        _CG.CGWarpMouseCursorPosition(_CGPoint(float(x), float(y)))

    def _click_at(x, y, down, up, button):
        pos = _CGPoint(float(x), float(y))
        d = _CG.CGEventCreateMouseEvent(None, down, pos, button)
        u = _CG.CGEventCreateMouseEvent(None, up, pos, button)
        if not d or not u:
            raise RuntimeError("CGEventCreateMouseEvent failed")
        try:
            _CG.CGEventPost(_kCGHIDEventTap, d)
            _CG.CGEventPost(_kCGHIDEventTap, u)
        finally:
            _CG.CFRelease(d)
            _CG.CFRelease(u)

    def click(x, y):
        _click_at(x, y, _kCGEventLeftMouseDown, _kCGEventLeftMouseUp,
                  _kCGMouseButtonLeft)

    def rclick(x, y):
        _click_at(x, y, _kCGEventRightMouseDown, _kCGEventRightMouseUp,
                  _kCGMouseButtonRight)

    def type_text(text):
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        subprocess.run(
            ["osascript", "-e",
             'tell application "System Events" to keystroke "{}"'.format(escaped)],
            check=True,
        )

    def screenshot(path=None):
        if not path:
            path = "/tmp/macpilot_{}.png".format(int(time.time()))
        subprocess.run(["screencapture", "-x", "-t", "png", path], check=True)
        return path


# ===========================================================================
# Linux backend — X11 + XTest via ctypes
# ===========================================================================
elif PLATFORM == "linux":

    _x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    _xtst = ctypes.CDLL(ctypes.util.find_library("Xtst") or "libXtst.so.6")

    _x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    _x11.XOpenDisplay.restype = ctypes.c_void_p
    _x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    _x11.XFlush.argtypes = [ctypes.c_void_p]
    _x11.XQueryPointer.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_uint),
    ]
    _x11.XQueryPointer.restype = ctypes.c_int
    _x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
    _x11.XStringToKeysym.restype = ctypes.c_ulong
    _x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    _x11.XKeysymToKeycode.restype = ctypes.c_uint

    _xtst.XTestFakeMotionEvent.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong,
    ]
    _xtst.XTestFakeMotionEvent.restype = ctypes.c_int
    _xtst.XTestFakeButtonEvent.argtypes = [
        ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong,
    ]
    _xtst.XTestFakeButtonEvent.restype = ctypes.c_int
    _xtst.XTestFakeKeyEvent.argtypes = [
        ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong,
    ]
    _xtst.XTestFakeKeyEvent.restype = ctypes.c_int

    def _display():
        d = _x11.XOpenDisplay(None)
        if not d:
            raise RuntimeError("Cannot open X display (is DISPLAY set?)")
        return d

    def get_pos():
        d = _display()
        try:
            rx = ctypes.c_int(); ry = ctypes.c_int()
            wx = ctypes.c_int(); wy = ctypes.c_int()
            _x11.XQueryPointer(d, 0, None, None,
                               ctypes.byref(rx), ctypes.byref(ry),
                               ctypes.byref(wx), ctypes.byref(wy), None)
            return (rx.value, ry.value)
        finally:
            _x11.XCloseDisplay(d)

    def move(x, y):
        d = _display()
        try:
            _xtst.XTestFakeMotionEvent(d, -1, int(x), int(y), 0)
            _x11.XFlush(d)
        finally:
            _x11.XCloseDisplay(d)

    def _click(x, y, button):
        move(x, y)
        d = _display()
        try:
            _xtst.XTestFakeButtonEvent(d, button, 1, 0)  # press
            _xtst.XTestFakeButtonEvent(d, button, 0, 0)  # release
            _x11.XFlush(d)
        finally:
            _x11.XCloseDisplay(d)

    def click(x, y):
        _click(x, y, 1)  # button 1 = left

    def rclick(x, y):
        _click(x, y, 3)  # button 3 = right

    def type_text(text):
        d = _display()
        try:
            for ch in text:
                ks = _x11.XStringToKeysym(ch.encode())
                if not ks:
                    continue  # skip unmapped chars
                kc = _x11.XKeysymToKeycode(d, ks)
                if not kc:
                    continue
                _xtst.XTestFakeKeyEvent(d, kc, 1, 0)
                _xtst.XTestFakeKeyEvent(d, kc, 0, 0)
            _x11.XFlush(d)
        finally:
            _x11.XCloseDisplay(d)

    def screenshot(path=None):
        if not path:
            path = "/tmp/macpilot_{}.png".format(int(time.time()))
        for tool in (["import", "-window", "root"], ["scrot"], ["gnome-screenshot", "-f"]):
            cmd = tool + [path] if tool[0] != "import" else tool + [path]
            try:
                subprocess.run(cmd, check=True, capture_output=True)
                return path
            except (FileNotFoundError, subprocess.CalledProcessError):
                continue
        raise RuntimeError(
            "No screenshot tool found. Install one of: ImageMagick (import), "
            "scrot, or gnome-screenshot."
        )


# ===========================================================================
# Windows backend — user32 via ctypes
# ===========================================================================
elif PLATFORM == "windows":

    _user32 = ctypes.windll.user32

    class _POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    _user32.GetCursorPos.argtypes = [ctypes.POINTER(_POINT)]
    _user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    _user32.mouse_event.argtypes = [
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
        ctypes.c_uint32, ctypes.c_ulong,
    ]

    _MOUSEEVENTF_LEFTDOWN = 0x0002
    _MOUSEEVENTF_LEFTUP = 0x0004
    _MOUSEEVENTF_RIGHTDOWN = 0x0008
    _MOUSEEVENTF_RIGHTUP = 0x0010

    def get_pos():
        p = _POINT()
        _user32.GetCursorPos(ctypes.byref(p))
        return (p.x, p.y)

    def move(x, y):
        _user32.SetCursorPos(int(x), int(y))

    def _click(x, y, down, up):
        move(x, y)
        _user32.mouse_event(down, 0, 0, 0, 0)
        _user32.mouse_event(up, 0, 0, 0, 0)

    def click(x, y):
        _click(x, y, _MOUSEEVENTF_LEFTDOWN, _MOUSEEVENTF_LEFTUP)

    def rclick(x, y):
        _click(x, y, _MOUSEEVENTF_RIGHTDOWN, _MOUSEEVENTF_RIGHTUP)

    def type_text(text):
        # Unicode typing via SendInput (KEYEVENTF_UNICODE) — no keycode mapping.
        import ctypes.wintypes as wt

        class _KEYBDINPUT(ctypes.Structure):
            _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD),
                        ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

        class _INPUTUNION(ctypes.Union):
            _fields_ = [("ki", _KEYBDINPUT)]

        class _INPUT(ctypes.Structure):
            _fields_ = [("type", wt.DWORD), ("union", _INPUTUNION)]

        _user32.SendInput.argtypes = [ctypes.c_uint32, ctypes.POINTER(_INPUT), ctypes.c_int]
        _user32.SendInput.restype = ctypes.c_uint32

        KEYEVENTF_UNICODE = 0x0004
        KEYEVENTF_KEYUP = 0x0002
        INPUT_KEYBOARD = 1

        inputs = []
        for ch in text:
            for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
                kb = _KEYBDINPUT(0, ord(ch), flags, 0, None)
                inp = _INPUT(INPUT_KEYBOARD, _INPUTUNION(kb))
                inputs.append(inp)
        arr = (_INPUT * len(inputs))(*inputs)
        _user32.SendInput(len(inputs), arr, ctypes.sizeof(_INPUT))

    def screenshot(path=None):
        if not path:
            path = "macpilot_{}.png".format(int(time.time()))
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
            "$b = New-Object System.Drawing.Bitmap([System.Windows.Forms.Screen]::PrimaryScreen.Bounds.Width,"
            "[System.Windows.Forms.Screen]::PrimaryScreen.Bounds.Height);"
            "$g = [System.Drawing.Graphics]::FromImage($b);"
            "$g.CopyFromScreen(0,0,0,0,$b.Size);"
            "$b.Save('{}');$g.Dispose();$b.Dispose()".format(path)
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
        return path


# ===========================================================================
# Unknown platform
# ===========================================================================
else:
    def _unsupported(*a, **k):
        raise RuntimeError("mac-pilot: unsupported platform '{}'".format(PLATFORM))

    get_pos = move = click = rclick = type_text = screenshot = _unsupported


# ===========================================================================
# CLI router
# ===========================================================================

_USAGE = (
    "Usage: mac_pilot.py <command> [args]\n"
    "  pos                         current mouse position\n"
    "  move <x> <y>                warp cursor\n"
    "  click <x> <y>               left click\n"
    "  rclick <x> <y>              right click\n"
    "  type <text>                 type text\n"
    "  screenshot [path]           silent PNG screenshot\n"
)


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) < 2:
        print(_USAGE)
        return 1

    cmd = argv[1]
    try:
        if cmd == "pos":
            p = get_pos()
            print("{} {}".format(p[0], p[1]))
        elif cmd == "move" and len(argv) == 4:
            move(int(argv[2]), int(argv[3]))
        elif cmd in ("click", "rclick") and len(argv) == 4:
            (click if cmd == "click" else rclick)(int(argv[2]), int(argv[3]))
        elif cmd == "type" and len(argv) == 3:
            type_text(argv[2])
        elif cmd == "screenshot":
            path = argv[2] if len(argv) > 2 else None
            print("Saved: {}".format(screenshot(path)))
        else:
            print(_USAGE)
            return 1
    except Exception as e:
        print("mac-pilot error: {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
