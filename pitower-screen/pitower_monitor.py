#!/usr/bin/env python3
"""PiTower Monitor: the PiTower's vital signs in a small window on a PC's desktop, for when the case is out of
sight. Three looks, switched from its right-click menu:

  CARD         a panel for a corner of the screen: CPU, temperature, health, memory, SSD, network
  STRIP        all of that in one thin bar along an edge of the screen
  CASE MIRROR  the case's own screen, live, with its LEDs, beside the numbers

It warns in colour (amber, then red) and, on Windows, with a notification when the Pi stops answering for a
minute, runs hot, throttles, runs short of power or fills its SSD.

It reads `pitower-stats --watch` on the Pi over SSH, so the PC needs an SSH key the Pi accepts, the same as
PiTower Launcher; the Pi's address is shared with the launcher (pc/save/launcher.json). On the Pi's own
desktop it runs pitower-stats directly.

Mouse: drag to move it, right-click for the menu (look, size, where it sits, notifications, starting with
Windows, the Pi's address), double-click to open PiTower Launcher. Keys: 1 2 3 pick the look.

    python3 pitower_monitor.py [--host HOST] [--startup on|off]
"""
import base64
import collections
import io
import json
import math
import os
import queue
import shutil
import struct
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
WINDOWS = os.name == "nt"
if WINDOWS:
    import ctypes
    from ctypes import wintypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)     # per-monitor: real pixels, so the font stays sharp
    except (AttributeError, OSError):
        pass

import pygame  # noqa: E402

import catalog  # noqa: E402
from overclock import font  # noqa: E402
from pitower_launcher import LOCAL, NO_WINDOW, PC_DIR, load_host, play_on_pc, save_host  # noqa: E402
from pitower_launcher import HOST_OK, explain  # noqa: E402

SAVE = (os.path.join(PC_DIR, "save", "monitor.json") if os.path.isdir(PC_DIR)
        else os.path.join(os.path.expanduser("~"), ".config", "pitower-monitor.json"))
ICON_DIR = os.path.dirname(SAVE)
TEXT, DIM, FAINT = (232, 236, 246), (128, 136, 160), (58, 64, 84)
PANEL, TRACK, DOTS = (11, 14, 28), (30, 36, 56), (22, 26, 42)
CYAN, GREEN, AMBER, RED = (90, 200, 255), (110, 255, 150), (255, 190, 70), (255, 90, 90)
VIOLET, PINK = (150, 140, 255), (255, 140, 255)
VIEWS = ("card", "strip", "mirror")
SIZES = {"card": (300, 384), "strip": (1300, 52), "mirror": (452, 330)}
STRIP_SEGS = (176, 158, 166, 150, 150, 150, 136, 214)
ZOOMS = (1.0, 1.5, 2.0, 2.5, 3.0)
LAYERS = ("desktop", "normal", "top")
HISTORY = 120                       # seconds of CPU and temperature in the little graphs
MIRROR_FPS = 8
STARTUP_LNK = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs",
                           "Startup", "PiTower Monitor.lnk")


# ====================================================================== settings
def load_settings():
    s = {"view": "card", "zoom": None, "layer": "desktop", "notify": True, "pos": {}}
    try:
        with open(SAVE) as f:
            got = json.load(f)
        if isinstance(got, dict):
            s.update({k: v for k, v in got.items() if k in s})
    except (OSError, ValueError):
        pass
    if s["view"] not in VIEWS:
        s["view"] = "card"
    if s["layer"] not in LAYERS:
        s["layer"] = "desktop"
    if not isinstance(s["pos"], dict):
        s["pos"] = {}
    return s


def save_settings(s):
    try:
        os.makedirs(os.path.dirname(SAVE), exist_ok=True)
        with open(SAVE + ".tmp", "w") as f:
            json.dump(s, f, indent=1)
        os.replace(SAVE + ".tmp", SAVE)
    except OSError:
        pass


# ====================================================================== the feed from the Pi
def why(host, err):
    """(short, long) words for a connection problem."""
    e = err.lower()
    if "pitower-stats" in e and ("not found" in e or "no such file" in e):
        return "PI NEEDS UPDATE", "%s NEEDS THE LATEST INSTALL.SH (1.8) FOR THE MONITOR" % host.upper()
    long_ = explain(host.upper(), err)
    if "password" in e or "permission denied" in e:
        return "NEEDS SSH KEY", long_
    if "resolve" in e or "no such host" in e or "name or service" in e:
        return "CAN'T FIND PI", long_
    if "timed out" in e or "timeout" in e or "unreachable" in e or "refused" in e:
        return "NOT ANSWERING", "%s ISN'T ANSWERING" % host.upper()
    if "no ssh" in long_.lower():
        return "NO SSH HERE", long_
    return "CONNECTION LOST", "THE CONNECTION TO %s DROPPED" % host.upper()


class Feed:
    """pitower-stats --watch on the Pi (over SSH unless this is the Pi), read on a thread of its own. Starts
    again on its own when the connection drops, waiting a little longer each time it fails."""

    def __init__(self, host):
        self.host = host
        self.q = queue.Queue()
        self.fps = 0
        self.proc = None
        self.lock = threading.Lock()
        self.stopping = False
        threading.Thread(target=self._run, daemon=True, name="pitower-stats").start()

    def set_host(self, host):
        self.host = host
        self._kill()

    def mirror(self, fps):
        if fps != self.fps:
            self.fps = fps
            self._send("mirror %d" % fps)

    def stop(self):
        self.stopping = True
        self._kill()

    def _kill(self):
        with self.lock:
            p = self.proc
        if p:
            try:
                p.kill()
            except OSError:
                pass

    def _send(self, line):
        with self.lock:
            p = self.proc
        if p and p.stdin:
            try:
                p.stdin.write((line + "\n").encode("ascii"))
                p.stdin.flush()
            except (OSError, ValueError):
                pass

    def _command(self, host):
        if LOCAL:
            return ["pitower-stats", "--watch"]
        return ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6", "-o", "ServerAliveInterval=5",
                "-o", "ServerAliveCountMax=2", host, "pitower-stats --watch"]

    def _run(self):
        delay = 2.0
        while not self.stopping:
            host = self.host
            errs = collections.deque(maxlen=8)
            try:
                p = subprocess.Popen(self._command(host), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, creationflags=NO_WINDOW)
            except OSError as e:
                self.q.put(("down", host, str(e) or "no ssh here"))
                time.sleep(delay)
                delay = min(30.0, delay * 2)
                continue
            with self.lock:
                self.proc = p

            def drain(pipe=p.stderr):
                for raw in pipe:
                    errs.append(raw.decode("utf-8", "replace").strip())
            t = threading.Thread(target=drain, daemon=True)
            t.start()
            if self.fps:
                self._send("mirror %d" % self.fps)
            got = False
            for raw in p.stdout:
                try:
                    msg = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(msg, dict):
                    continue
                if "frame" in msg:
                    msg = self._picture(msg)
                    if msg is None:
                        continue
                got = True
                self.q.put(("data", host, msg))
            p.wait()
            t.join(1.0)
            with self.lock:
                self.proc = None
            if self.stopping:
                break
            if got:
                delay = 2.0
            self.q.put(("down", host, " ".join(e for e in errs if e) or "exit status %s" % p.returncode))
            if host == self.host:               # a changed host retries at once
                time.sleep(delay if not got else 1.0)
                delay = min(30.0, delay * 2)

    @staticmethod
    def _picture(msg):
        """Decode the case screen here, off the window's thread."""
        try:
            pic = pygame.image.load(io.BytesIO(base64.b64decode(msg["frame"])), "frame.jpg")
            leds = base64.b64decode(msg.get("leds") or "")
            return {"picture": pic, "leds": leds if len(leds) == 105 else None}
        except Exception:
            return None


# ====================================================================== what the Pi said, and what it means
def throttle_words(bits):
    """(now, earlier) for vcgencmd's throttling flags."""
    if not bits:
        return None, None
    now = ("LOW POWER" if bits & 0x1 else "THROTTLED" if bits & 0x6 else "TEMP LIMIT" if bits & 0x8 else None)
    old = bits >> 16
    earlier = ("LOW POWER EARLIER" if old & 0x1 else "THROTTLED EARLIER" if old & 0x6
               else "TEMP LIMIT EARLIER" if old & 0x8 else None)
    return now, earlier


def gb(n):
    return n / 2 ** 30                  # binary gigabytes, as the case's own panels count them


def rate(bps):
    if bps is None:
        return "--"
    for unit, size in (("MB/S", 1e6), ("KB/S", 1e3)):
        if bps >= size:
            return ("%.1f %s" if bps < 10 * size else "%.0f %s") % (bps / size, unit)
    return "%d B/S" % bps


def uptime_words(s):
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    return "UP %dD %dH %dM" % (d, h, m) if d else "UP %dH %dM" % (h, m) if h else "UP %dM" % m


def span_words(s):
    if s < 90:
        return "%d S" % s
    if s < 90 * 60:
        return "%d MIN" % round(s / 60)
    if s < 48 * 3600:
        return "%d H" % round(s / 3600)
    return "%d DAYS" % round(s / 86400)


def span_long(s):
    """45 seconds, 2 minutes, 3 hours, 2 days."""
    for unit, size, limit in (("second", 1, 90), ("minute", 60, 90 * 60), ("hour", 3600, 48 * 3600),
                              ("day", 86400, None)):
        if limit is None or s < limit:
            n = max(1, round(s / size))
            return "%d %s%s" % (n, unit, "" if n == 1 else "s")


class Vitals:
    def __init__(self):
        self.r = None               # the latest reading
        self.at = None              # when it came (monotonic)
        self.wall = None            # and on the clock
        self.started = time.monotonic()
        self.cpu = collections.deque(maxlen=HISTORY)
        self.temp = collections.deque(maxlen=HISTORY)
        self.peak = None
        self.picture = self.leds = None
        self.picture_at = 0.0
        self.problem = None         # (short, long) while the link is down
        self.connected = False

    def take(self, msg, now):
        if "picture" in msg:
            self.picture, self.picture_at = msg["picture"], now
            if msg["leds"]:
                self.leds = msg["leds"]
            return
        self.r, self.at, self.wall = msg, now, time.time()
        self.connected, self.problem = True, None
        self.cpu.append(msg.get("cpu") or 0.0)
        t = msg.get("temp")
        if t is not None:
            self.temp.append(t)
            self.peak = t if self.peak is None else max(self.peak, t)

    def lost(self, problem):
        self.connected = False
        self.problem = problem

    def state(self, now):
        """'wait' (no word yet), 'online', 'stale' (a few seconds quiet) or 'offline'."""
        if self.at is None:
            return "offline" if self.problem and now - self.started > 8 else "wait"
        age = now - self.at
        if age < 4:
            return "online"
        if age < 10 and self.connected:
            return "stale"
        return "offline"

    def quiet_for(self, now):
        return now - (self.at if self.at is not None else self.started)

    def health(self, now):
        """(level, words): level is ok, note, warn, bad, off or wait."""
        st = self.state(now)
        if st == "wait":
            return "wait", "CONNECTING"
        if st == "offline":
            return "off", "NO SIGNAL"
        r = self.r
        now_t, earlier = throttle_words(r.get("throttled"))
        temp = r.get("temp") or 0
        used, total = r.get("disk") or (0, 1)
        full = used / max(1, total)
        ssd_t = r.get("ssd_temp") or 0
        if now_t in ("LOW POWER", "THROTTLED"):
            return "bad", now_t
        if temp >= 80:
            return "bad", "HOT"
        if full >= 0.95:
            return "bad", "SSD FULL"
        if now_t:
            return "warn", now_t
        if temp >= 70:
            return "warn", "WARM"
        if full >= 0.90:
            return "warn", "SSD %d%%" % (full * 100)
        if ssd_t >= 70:
            return "warn", "SSD HOT"
        if earlier:
            return "note", earlier
        return "ok", "OK"


LEVEL_COL = {"ok": GREEN, "note": AMBER, "warn": AMBER, "bad": RED, "off": RED, "wait": DIM}


def temp_col(t):
    return DIM if t is None else GREEN if t < 65 else AMBER if t < 80 else RED


# ====================================================================== warnings as notifications
class Alerts:
    """Decides when a warning is worth a notification: once when it starts (after it has held for a moment),
    and again only after it has cleared."""

    HOLD = {"offline": 60, "hot": 10, "power": 0, "throttled": 0, "ssd": 0}

    def __init__(self, notify):
        self.notify = notify
        self.since, self.sent = {}, set()
        self.offline_sent_at = None

    def update(self, v, now, host):
        r = v.r or {}
        st = v.state(now)
        bits = r.get("throttled") or 0
        used, total = r.get("disk") or (0, 1)
        on = st in ("online", "stale")
        temp = r.get("temp") or 0
        active = {
            "offline": st == "offline",
            "hot": on and temp >= 80,
            "power": on and bool(bits & 0x1),
            "throttled": on and bool(bits & 0x6) and not bits & 0x1,
            "ssd": on and used / max(1, total) >= 0.90,
        }
        for key, is_on in active.items():
            if not is_on:
                self.since.pop(key, None)
                if key in self.sent:
                    self.sent.discard(key)
                    if key == "offline":
                        self._back(v, now)
                continue
            start = self.since.setdefault(key, now if key != "offline" else now - v.quiet_for(now))
            if key not in self.sent and now - start >= self.HOLD[key]:
                self.sent.add(key)
                self._send(key, v, now, host)

    def _send(self, key, v, now, host):
        r = v.r or {}
        temp = r.get("temp")
        if key == "offline":
            self.offline_sent_at = now
            if v.wall:
                body = "No word from it for %s. Last seen at %s." % (
                    span_long(v.quiet_for(now)), time.strftime("%H:%M", time.localtime(v.wall)))
            elif v.problem:
                body = v.problem[1].capitalize() + "."
            else:
                body = "It hasn't answered since the monitor started."
            self.notify("Your PiTower isn't responding", body, "error")
        elif key == "hot":
            self.notify("Your PiTower is running hot",
                        "%d°C. Check the airflow around it." % round(temp or 0), "warning")
        elif key == "power":
            self.notify("Your PiTower is short of power",
                        "The Pi reports under-voltage. Check its power supply and cable.", "warning")
        elif key == "throttled":
            self.notify("Your PiTower is throttling",
                        "It slowed itself down%s." % (" at %d°C" % round(temp) if temp else ""), "warning")
        elif key == "ssd":
            used, total = r.get("disk") or (0, 1)
            self.notify("Your PiTower's SSD is nearly full",
                        "%.0f of %.0f GB used." % (gb(used), gb(total)), "warning")

    def _back(self, v, now):
        r = v.r or {}
        gone = now - self.offline_sent_at if self.offline_sent_at else 0
        up = r.get("uptime")
        if up is not None and gone and up < gone + 120:
            body = "It restarted %s ago." % span_long(up)
        else:
            body = "It's answering again."
        self.notify("Your PiTower is back", body, "info")


# ====================================================================== Windows: window, menu, tray
if WINDOWS:
    user32, shell32, kernel32 = ctypes.windll.user32, ctypes.windll.shell32, ctypes.windll.kernel32
    HWND_TOP, HWND_BOTTOM, HWND_TOPMOST, HWND_NOTOPMOST = 0, 1, -1, -2
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE, SWP_FRAMECHANGED = 0x1, 0x2, 0x4, 0x10, 0x20
    GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x80, 0x40000
    MF_STRING, MF_CHECKED, MF_GRAYED, MF_POPUP, MF_SEPARATOR = 0x0, 0x8, 0x1, 0x10, 0x800
    TPM_RETURNCMD, TPM_RIGHTBUTTON = 0x100, 0x2
    WM_APP_TRAY = 0x8001
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, wintypes.UINT]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
    user32.CheckMenuRadioItem.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT, wintypes.UINT,
                                          wintypes.UINT]
    user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                      wintypes.HWND, ctypes.c_void_p]
    user32.CreatePopupMenu.restype = wintypes.HMENU
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int,
                                  ctypes.c_int, wintypes.UINT]
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user32.MonitorFromPoint.restype = wintypes.HANDLE
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

    class GUID(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                    ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                    ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                    ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT),
                    ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD), ("guidItem", GUID),
                    ("hBalloonIcon", wintypes.HICON)]
    shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]


def dark_menus():
    """Ask for dark right-click menus to match the widget (uxtheme's unnamed SetPreferredAppMode and
    FlushMenuThemes, which Windows 10 1903 and later have). Light menus if it isn't there."""
    try:
        ux = ctypes.WinDLL("uxtheme")
        ux[135](2)                                          # ForceDark
        ux[136]()
    except (AttributeError, OSError):
        pass


def glyph(size, col):
    """The monitor's icon: a little screen with a pulse across it, in col."""
    big = size * 4
    s = pygame.Surface((big, big), pygame.SRCALPHA)
    m = big // 16
    pygame.draw.rect(s, (20, 24, 40), (m, m, big - 2 * m, big - 2 * m), border_radius=big // 5)
    pygame.draw.rect(s, col, (m, m, big - 2 * m, big - 2 * m), max(2, big // 14), border_radius=big // 5)
    pts = [(0.14, 0.58), (0.34, 0.58), (0.43, 0.30), (0.55, 0.78), (0.64, 0.48), (0.86, 0.48)]
    pygame.draw.lines(s, col, False, [(x * big, y * big) for x, y in pts], max(2, big // 11))
    return pygame.transform.smoothscale(s, (size, size))


def write_ico(path, col, sizes=(16, 20, 24, 32, 40, 48, 64, 256)):
    """An .ico of glyph() at several sizes: 32-bit bitmaps, and PNG for 256."""
    blobs = []
    for n in sizes:
        surf = glyph(n, col)
        if n >= 256:
            buf = io.BytesIO()
            pygame.image.save(surf, buf, "icon.png")
            blobs.append((n, buf.getvalue()))
            continue
        px = bytearray(pygame.image.tostring(surf, "RGBA", True))     # bottom row first, as a DIB wants
        px[0::4], px[2::4] = px[2::4], px[0::4]                         # RGBA -> BGRA
        mask = bytes(((n + 31) // 32) * 4 * n)
        head = struct.pack("<IiiHHIIiiII", 40, n, n * 2, 1, 32, 0, len(px) + len(mask), 0, 0, 0, 0)
        blobs.append((n, head + bytes(px) + mask))
    out = struct.pack("<HHH", 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    for n, data in blobs:
        out += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(path, "wb") as f:
        f.write(out + b"".join(d for _, d in blobs))


class Tray:
    """The icon by the clock: its colour is the Pi's health, its tooltip the headline numbers, and it carries
    the notifications. Clicks come back to the window as WM_APP_TRAY system events."""

    COLS = {"ok": CYAN, "note": CYAN, "warn": AMBER, "bad": RED, "off": RED, "wait": DIM}

    def __init__(self, hwnd):
        self.hwnd, self.ok = hwnd, False
        self.icons, self.level, self.tip = {}, None, ""
        try:
            os.makedirs(ICON_DIR, exist_ok=True)
            size = user32.GetSystemMetrics(49)                  # SM_CXSMICON, at this screen's scaling
            for level, col in self.COLS.items():
                path = os.path.join(ICON_DIR, "monitor-%s.ico" % level)
                write_ico(path, col, (16, 20, 24, 32, 40, 48))
                self.icons[level] = user32.LoadImageW(None, path, 1, size, size, 0x10)   # LR_LOADFROMFILE
            self.ok = all(self.icons.values()) and self._call(0, 0x1 | 0x2 | 0x4, "wait", "PiTower Monitor")
        except Exception:
            self.ok = False

    def _data(self, flags, level, tip):
        d = NOTIFYICONDATAW()
        d.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        d.hWnd, d.uID, d.uFlags = self.hwnd, 1, flags
        d.uCallbackMessage = WM_APP_TRAY
        d.hIcon = self.icons.get(level) or 0
        d.szTip = tip[:127]
        return d

    def _call(self, msg, flags, level, tip):
        return bool(shell32.Shell_NotifyIconW(msg, ctypes.byref(self._data(flags, level, tip))))

    def update(self, level, tip):
        if self.ok and (level, tip) != (self.level, self.tip):
            self.level, self.tip = level, tip
            self._call(1, 0x2 | 0x4, level, tip)

    def notify(self, title, text, kind):
        if not self.ok:
            return
        d = self._data(0x10, self.level or "wait", self.tip)
        d.szInfoTitle, d.szInfo = title[:63], text[:255]
        d.dwInfoFlags = {"info": 1, "warning": 2, "error": 3}.get(kind, 1)
        shell32.Shell_NotifyIconW(1, ctypes.byref(d))

    def close(self):
        if self.ok:
            self._call(2, 0, "wait", "")
            self.ok = False


def notify_elsewhere(title, text, kind):
    """Linux desktops: notify-send, if it's there."""
    if shutil.which("notify-send"):
        try:
            subprocess.Popen(["notify-send", "-u", "critical" if kind == "error" else "normal", title, text])
        except OSError:
            pass


def startup_enabled():
    return WINDOWS and os.path.exists(STARTUP_LNK)


def set_startup(on):
    """Add or remove the shortcut in the Startup folder that opens the monitor when Windows signs in."""
    if not WINDOWS:
        return False
    if not on:
        try:
            os.remove(STARTUP_LNK)
        except OSError:
            pass
        return True
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    exe = exe if os.path.exists(exe) else sys.executable
    script = os.path.join(PC_DIR, "monitor.pyw")
    icon = os.path.join(PC_DIR, "monitor.ico")

    def q(s):
        return "'" + s.replace("'", "''") + "'"
    ps = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut(%s); $s.TargetPath = %s; "
          "$s.Arguments = %s; $s.WorkingDirectory = %s; $s.IconLocation = %s; "
          "$s.Description = 'PiTower Monitor'; $s.Save()") % (
        q(STARTUP_LNK), q(exe), q('"%s"' % script), q(PC_DIR), q(icon + ",0"))
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                            base64.b64encode(ps.encode("utf-16-le")).decode("ascii")],
                           capture_output=True, timeout=30, creationflags=NO_WINDOW)
        return r.returncode == 0 and os.path.exists(STARTUP_LNK)
    except (OSError, subprocess.SubprocessError):
        return False


# ====================================================================== drawing
class Pen:
    """Draws in layout units at a zoom, with the pixel font at whole-number scales so it stays sharp."""

    def __init__(self, surf, z):
        self.s, self.z = surf, z

    def p(self, v):
        return int(round(v * self.z))

    def r(self, x, y, w, h):
        X, Y = self.p(x), self.p(y)
        return pygame.Rect(X, Y, max(1, self.p(x + w) - X), max(1, self.p(y + h) - Y))

    def fs(self, scale):
        return max(1, int(round(scale * self.z)))

    def tw(self, s, scale=2, f="big"):
        return font.width(s, self.fs(scale), f) / self.z

    def text(self, s, x, y, col=TEXT, scale=2, f="big", align="left"):
        return font.draw(self.s, s, self.p(x), self.p(y), col, self.fs(scale), align, None, f) / self.z

    def fit(self, s, width, scale=2):
        """big at `scale` if it fits `width`, else tiny."""
        return "big" if self.tw(s, scale, "big") <= width else "tiny"

    def temp(self, x, y, value, col, scale=2, f="big", align="left"):
        """A temperature with a drawn degree ring (the pixel font has no degree sign)."""
        fs = self.fs(scale)
        if value is None:
            return self.text("--", x, y, col, scale, f, align)
        num = "%d" % round(value)
        nw, cw = font.width(num, fs, f), font.width("C", fs, f)
        rr = max(2, fs)
        total = nw + fs + 2 * rr + fs + cw
        X, Y = self.p(x), self.p(y)
        X -= total if align == "right" else total // 2 if align == "center" else 0
        font.draw(self.s, num, X, Y, col, fs, "left", None, f)
        pygame.draw.circle(self.s, col, (X + nw + fs + rr, Y + rr), rr, max(1, (fs + 1) // 2))
        font.draw(self.s, "C", X + nw + fs + 2 * rr + fs, Y, col, fs, "left", None, f)
        return total / self.z

    def line(self, col, a, b):
        pygame.draw.line(self.s, col, (self.p(a[0]), self.p(a[1])), (self.p(b[0]), self.p(b[1])), max(1, self.p(1)))

    def bar(self, x, y, w, h, frac, col):
        R = self.r(x, y, w, h)
        pygame.draw.rect(self.s, TRACK, R, border_radius=R.h // 2)
        if frac > 0:
            pygame.draw.rect(self.s, col, (R.x, R.y, max(R.h, round(R.w * min(1.0, frac))), R.h),
                             border_radius=R.h // 2)

    def spark(self, x, y, w, h, data, col, lo, hi):
        """The last HISTORY seconds, newest at the right edge."""
        R = self.r(x, y, w, h)
        pygame.draw.line(self.s, TRACK, (R.x, R.bottom - 1), (R.right - 1, R.bottom - 1))
        data = list(data)
        if len(data) < 2:
            return
        step = (R.w - 1) / (HISTORY - 1)
        pts = [(R.right - 1 - (len(data) - 1 - i) * step,
                R.bottom - 1 - (min(hi, max(lo, v)) - lo) / (hi - lo) * (R.h - 2)) for i, v in enumerate(data)]
        fill = pygame.Surface(R.size, pygame.SRCALPHA)
        poly = [(px - R.x, py - R.y) for px, py in pts] + [(pts[-1][0] - R.x, R.h), (pts[0][0] - R.x, R.h)]
        pygame.draw.polygon(fill, col + (46,), poly)
        self.s.blit(fill, R)
        pygame.draw.lines(self.s, col, False, pts, max(1, self.p(1.5)))
        pygame.draw.circle(self.s, col, (round(pts[-1][0]), round(pts[-1][1])), max(2, self.p(2.5)))

    def dot(self, x, y, col, r, glow=True):
        X, Y, R = self.p(x), self.p(y), max(2, self.p(r))
        if glow:
            g = pygame.Surface((R * 6, R * 6))
            g.fill((0, 0, 0))
            for k in range(R * 3, R, -1):
                a = (R * 3 - k) / (R * 3) * 0.45
                pygame.draw.circle(g, tuple(int(c * a) for c in col), (R * 3, R * 3), k)
            self.s.blit(g, (X - R * 3, Y - R * 3), special_flags=pygame.BLEND_ADD)
        pygame.draw.circle(self.s, col, (X, Y), R)

    def wifi(self, x, y, bars, col):
        for i in range(4):
            h = 4 + i * 3
            pygame.draw.rect(self.s, col if i < bars else TRACK, self.r(x + i * 5, y + 13 - h, 3, h))

    def chip(self, x, y, w, h, label, value, col):
        R = self.r(x, y, w, h)
        pygame.draw.rect(self.s, tuple(v // 6 for v in col), R, border_radius=self.p(6))
        pygame.draw.rect(self.s, tuple(v // 2 for v in col), R, max(1, self.p(1)), border_radius=self.p(6))
        lw = self.text(label, x + 10, y + h / 2 - 5, DIM, 2, "tiny") if label else 0
        room = w - 20 - lw - (10 if label else 0)
        f = self.fit(value, room)
        self.text(value, x + w - 10, y + h / 2 - (7 if f == "big" else 5), col, 2, f, "right")


def wrap(text, width_chars):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width_chars:
            lines.append(line)
            line = word
        else:
            line = word if not line else line + " " + word
    return lines + [line] if line else lines


# ====================================================================== the app
class App:
    def __init__(self):
        self.settings = load_settings()
        self.host = "THIS PI" if LOCAL else load_host(sys.argv)
        pygame.init()
        pygame.display.set_caption("PiTower Monitor")
        try:
            pygame.display.set_icon(glyph(32, CYAN))
        except pygame.error:
            pass
        if self.settings["zoom"] not in ZOOMS:
            self.settings["zoom"] = self._default_zoom()
        self.view = self.settings["view"]
        self.hwnd = self.win = None
        self.border = None
        self.tray = None
        self._open_window()
        self.v = Vitals()
        self.feed = Feed(self.host)
        self._tray_for(self.hwnd)
        self.alerts = Alerts(self._notify)
        self.editing = None
        self.drag = None
        self.last_click = 0.0
        self.last_loop = time.monotonic()
        self.next_layer = 0.0
        self.bg_cache, self.thumbs = {}, {}

    # ------------------------------------------------------------ window
    @staticmethod
    def _default_zoom():
        dpi = 96
        if WINDOWS:
            try:
                dpi = user32.GetDpiForSystem()
            except (AttributeError, OSError):
                pass
        return min(ZOOMS, key=lambda z: abs(z - dpi / 96))

    def size(self):
        w, h = SIZES[self.view]
        z = self.settings["zoom"]
        return int(round(w * z)), int(round(h * z))

    def _tray_for(self, hwnd):
        if not (WINDOWS and hwnd) or (self.tray and self.tray.hwnd == hwnd):
            return
        if self.tray:
            self.tray.close()
        self.tray = Tray(hwnd)
        if not self.tray.ok:
            self.tray = None

    def _open_window(self):
        self.win = pygame.display.set_mode(self.size(), pygame.NOFRAME | (pygame.HIDDEN if WINDOWS else 0))
        if not WINDOWS:
            return
        hwnd = pygame.display.get_wm_info().get("window")
        if not hwnd:
            return
        if hwnd != self.hwnd:
            self.hwnd, self.border = hwnd, None
            ex = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
            # a tool window: no taskbar button and no Alt+Tab entry (the tray icon stands in)
            user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
            try:
                v = ctypes.c_int(2)                     # Windows 11: round the corners
                ctypes.windll.dwmapi.DwmSetWindowAttribute(self.hwnd, 33, ctypes.byref(v), 4)
            except (AttributeError, OSError):
                pass
            sdl = ctypes.CDLL(os.path.join(os.path.dirname(pygame.__file__), "SDL2.dll"))
            sdl.SDL_EventState(0x201, 1)               # SDL_SYSWMEVENT: the tray's clicks
            pygame.event.set_allowed(pygame.SYSWMEVENT)
            dark_menus()
        x, y = self._place()
        user32.SetWindowPos(self.hwnd, 0, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
        user32.ShowWindow(self.hwnd, 4)                # SW_SHOWNOACTIVATE
        self._apply_layer()
        if hasattr(self, "alerts"):                    # not on the first open: the tray comes after
            self._tray_for(self.hwnd)

    def _place(self):
        """The saved spot for this look if it's still on a screen, else the top right of the main one."""
        w, h = self.size()
        pos = self.settings["pos"].get(self.view)
        if isinstance(pos, list) and len(pos) == 2:
            pt = wintypes.POINT(int(pos[0]) + w // 2, int(pos[1]) + min(h // 2, 20))
            if user32.MonitorFromPoint(pt, 0):         # MONITOR_DEFAULTTONULL
                return int(pos[0]), int(pos[1])
        area = wintypes.RECT()
        user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)     # SPI_GETWORKAREA
        m = int(24 * self.settings["zoom"])
        if self.view == "strip":
            return (area.left + area.right - w) // 2, area.top + m
        return area.right - w - m, area.top + m

    def _apply_layer(self):
        if not (WINDOWS and self.hwnd):
            return
        layer = self.settings["layer"]
        after = HWND_BOTTOM if layer == "desktop" else HWND_TOPMOST if layer == "top" else HWND_NOTOPMOST
        user32.SetWindowPos(self.hwnd, after, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def _set_border(self, col):
        if WINDOWS and self.hwnd and col != self.border:
            self.border = col
            try:
                c = ctypes.c_uint(col[0] | col[1] << 8 | col[2] << 16)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(self.hwnd, 34, ctypes.byref(c), 4)   # border colour
            except (AttributeError, OSError):
                pass

    def switch(self, view):
        if view == self.view or view not in VIEWS:
            return
        self.view = self.settings["view"] = view
        save_settings(self.settings)
        self._open_window()

    def set_zoom(self, z):
        self.settings["zoom"] = z
        save_settings(self.settings)
        self._open_window()

    # ------------------------------------------------------------ menu and clicks
    def menu(self):
        if not WINDOWS or not self.hwnd:
            self.switch(VIEWS[(VIEWS.index(self.view) + 1) % len(VIEWS)])
            return
        m = user32.CreatePopupMenu()
        sizes, layers = user32.CreatePopupMenu(), user32.CreatePopupMenu()
        add = user32.AppendMenuW
        for i, (v, label) in enumerate((("card", "Card"), ("strip", "Strip"), ("mirror", "Case mirror"))):
            add(m, MF_STRING, 10 + i, label)
        user32.CheckMenuRadioItem(m, 10, 12, 10 + VIEWS.index(self.view), 0)
        add(m, MF_SEPARATOR, 0, None)
        for i, z in enumerate(ZOOMS):
            add(sizes, MF_STRING, 20 + i, "%d%%" % (z * 100))
        user32.CheckMenuRadioItem(sizes, 20, 20 + len(ZOOMS) - 1, 20 + ZOOMS.index(self.settings["zoom"]), 0)
        add(m, MF_POPUP, sizes, "Size")
        for i, label in enumerate(("On the desktop, under windows", "Like a normal window", "Always on top")):
            add(layers, MF_STRING, 30 + i, label)
        user32.CheckMenuRadioItem(layers, 30, 32, 30 + LAYERS.index(self.settings["layer"]), 0)
        add(m, MF_POPUP, layers, "Keep it")
        add(m, MF_SEPARATOR, 0, None)
        add(m, MF_STRING | (MF_CHECKED if self.settings["notify"] else 0), 40, "Notifications for warnings")
        add(m, MF_STRING | (MF_GRAYED if not self.tray else 0), 42, "Send a test notification")
        add(m, MF_STRING | (MF_CHECKED if startup_enabled() else 0), 41, "Start with Windows")
        add(m, MF_SEPARATOR, 0, None)
        add(m, MF_STRING, 50, "Open PiTower Launcher")
        add(m, MF_STRING, 51, "Open a terminal on the Pi (SSH)")
        add(m, MF_STRING, 52, "Pi address: %s..." % self.host)
        add(m, MF_SEPARATOR, 0, None)
        add(m, MF_STRING, 60, "Quit PiTower Monitor")
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(m, TPM_RETURNCMD | TPM_RIGHTBUTTON, pt.x, pt.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, 0, 0, 0)
        user32.DestroyMenu(m)
        self.command(cmd)

    def command(self, cmd):
        if 10 <= cmd <= 12:
            self.switch(VIEWS[cmd - 10])
        elif 20 <= cmd < 20 + len(ZOOMS):
            self.set_zoom(ZOOMS[cmd - 20])
        elif 30 <= cmd <= 32:
            self.settings["layer"] = LAYERS[cmd - 30]
            save_settings(self.settings)
            self._apply_layer()
        elif cmd == 40:
            self.settings["notify"] = not self.settings["notify"]
            save_settings(self.settings)
        elif cmd == 41:
            set_startup(not startup_enabled())
        elif cmd == 42 and self.tray:
            self.tray.notify("PiTower Monitor", "Notifications are working. This is how warnings will look.", "info")
        elif cmd == 50:
            self.open_launcher()
        elif cmd == 51:
            self.open_terminal()
        elif cmd == 52:
            self.editing = "" if self.host == "THIS PI" else self.host
            if WINDOWS and self.hwnd:
                user32.SetForegroundWindow(self.hwnd)
        elif cmd == 60:
            self.running = False

    def open_launcher(self):
        try:
            play_on_pc("launcher.pyw")
        except OSError:
            pass

    def open_terminal(self):
        if LOCAL:
            return
        try:
            if WINDOWS:
                wt = shutil.which("wt")
                args = [wt, "ssh", self.host] if wt else ["ssh", self.host]
                subprocess.Popen(args, creationflags=0 if wt else subprocess.CREATE_NEW_CONSOLE)
            elif shutil.which("x-terminal-emulator"):
                subprocess.Popen(["x-terminal-emulator", "-e", "ssh", self.host])
        except OSError:
            pass

    def _notify(self, title, text, kind):
        if not self.settings["notify"]:
            return
        if self.tray:
            self.tray.notify(title, text, kind)
        elif not WINDOWS:
            notify_elsewhere(title, text, kind)

    def _cursor(self):
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y

    def _window_pos(self):
        rc = wintypes.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(rc))
        return rc.left, rc.top

    def _drag_step(self, now):
        """Move with the mouse while the left button is held; a press that didn't move is a click."""
        held = bool(user32.GetAsyncKeyState(0x01) & 0x8000)
        cx, cy = self._cursor()
        sx, sy, wx, wy, moved = self.drag
        if abs(cx - sx) + abs(cy - sy) > 3:
            moved = True
        if moved:
            user32.SetWindowPos(self.hwnd, 0, wx + cx - sx, wy + cy - sy, 0, 0,
                                SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
        self.drag = (sx, sy, wx, wy, moved)
        if held:
            return
        self.drag = None
        if moved:
            self.settings["pos"][self.view] = list(self._window_pos())
            save_settings(self.settings)
        else:
            if now - self.last_click < 0.45:
                self.open_launcher()
                self.last_click = 0.0
            else:
                self.last_click = now
        self.next_layer = now + 1.5

    def _tray_event(self, ev):
        if getattr(ev, "msg", None) != WM_APP_TRAY:
            return
        what = ev.lparam & 0xFFFF
        if what == 0x205:                                       # right button up
            self.menu()
        elif what == 0x202:                                     # left button up: bring it forward a moment
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
            self.next_layer = time.monotonic() + 5.0
        elif what == 0x203:                                     # double-click
            self.open_launcher()

    def key(self, ev):
        if self.editing is not None:
            if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                host = self.editing.strip()
                if HOST_OK.fullmatch(host) and not host.startswith("-"):
                    self.host = host
                    save_host(host)
                    self.v = Vitals()
                    self.feed.set_host(host)
                self.editing = None
            elif ev.key == pygame.K_ESCAPE:
                self.editing = None
            elif ev.key == pygame.K_BACKSPACE:
                self.editing = self.editing[:-1]
            elif ev.unicode and HOST_OK.fullmatch(ev.unicode) and len(self.editing) < 60:
                self.editing += ev.unicode
            return
        if ev.unicode in ("1", "2", "3"):
            self.switch(VIEWS[int(ev.unicode) - 1])

    # ------------------------------------------------------------ main loop
    def run(self):
        clock = pygame.time.Clock()
        self.running = True
        start = time.monotonic()
        while self.running:
            now = time.monotonic()
            if now - self.last_loop > 15:            # the PC slept: give the link a fresh minute
                self.v.at = None if self.v.at is None else now - 4
                self.v.started = now
                self.alerts.since.pop("offline", None)
            self.last_loop = now
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.running = False
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and WINDOWS and self.hwnd:
                    self.drag = self._cursor() + self._window_pos() + (False,)
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and not WINDOWS:
                    if now - self.last_click < 0.45:
                        self.open_launcher()
                    self.last_click = now
                elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 3:
                    self.menu()
                elif ev.type == pygame.KEYDOWN:
                    self.key(ev)
                elif ev.type == pygame.SYSWMEVENT:
                    self._tray_event(ev)
                elif ev.type == getattr(pygame, "WINDOWFOCUSLOST", -1):
                    self.next_layer = min(self.next_layer, now + 0.5)
            if self.drag:
                self._drag_step(now)
            self._pump(now)
            self.feed.mirror(MIRROR_FPS if self.view == "mirror" else 0)
            level, words = self.v.health(now)
            self.alerts.update(self.v, now, self.host)
            if self.tray:
                self.tray.update(level, self._tip(now, words))
            if WINDOWS and now >= self.next_layer and not self.drag and self.editing is None:
                self._apply_layer()
                self.next_layer = now + 2.0
            self.draw(now - start, now, level, words)
            pygame.display.flip()
            clock.tick(60 if self.drag else 20 if self.view == "mirror" or level in ("warn", "bad", "off") else 10)
        self.feed.stop()
        if self.tray:
            self.tray.close()
        pygame.quit()

    def _pump(self, now):
        while True:
            try:
                kind, host, msg = self.feed.q.get_nowait()
            except queue.Empty:
                return
            if host != self.feed.host:
                continue
            if kind == "data":
                if "picture" in msg:
                    try:
                        msg["picture"] = msg["picture"].convert()
                    except pygame.error:
                        continue
                self.v.take(msg, now)
            elif kind == "down":
                self.v.lost(why(host, msg))

    def _tip(self, now, words):
        r = self.v.r
        st = self.v.state(now)
        if st in ("online", "stale") and r:
            t = r.get("temp")
            return "PiTower: %s, CPU %d%%%s" % (words, round(r.get("cpu") or 0),
                                               ", %d°C" % round(t) if t is not None else "")
        if st == "wait":
            return "PiTower: connecting to %s" % self.host
        return "PiTower: %s" % (self.v.problem[1].capitalize() if self.v.problem else "not responding")

    # ------------------------------------------------------------ drawing
    def _background(self, size):
        bg = self.bg_cache.get(size)
        if bg is None:
            z = self.settings["zoom"]
            bg = pygame.Surface(size)
            bg.fill(PANEL)
            step = max(6, int(round(18 * z)))
            for y in range(step // 2, size[1], step):
                for x in range(step // 2, size[0], step):
                    bg.set_at((x, y), DOTS)
            self.bg_cache = {size: bg}
        return bg

    def draw(self, t, now, level, words):
        s = self.win
        s.blit(self._background(s.get_size()), (0, 0))
        pen = Pen(s, self.settings["zoom"])
        accent = {"warn": AMBER, "bad": RED, "off": RED}.get(level, CYAN)
        self._set_border(accent)
        if level in ("warn", "bad", "off"):
            self._rim(s, accent, 0.55 + 0.45 * math.sin(t * 3.0))
        getattr(self, "draw_" + self.view)(pen, now, level, words)
        if self.editing is not None:
            self._edit_box(pen, t)

    @staticmethod
    def _rim(s, col, k):
        g = pygame.Surface(s.get_size())
        g.fill((0, 0, 0))
        w, h = s.get_size()
        n = max(4, min(w, h) // 14)
        for i in range(n):
            a = (1 - i / n) ** 2 * 0.5 * k
            pygame.draw.rect(g, tuple(int(c * a) for c in col), (i, i, w - 2 * i, h - 2 * i), 1)
        s.blit(g, (0, 0), special_flags=pygame.BLEND_ADD)

    def _status(self, now):
        """(dot colour, words) for the connection."""
        st = self.v.state(now)
        if st == "online":
            return GREEN, "ONLINE"
        if st == "stale":
            return AMBER, "WAITING"
        if st == "wait":
            return AMBER if int(now * 2) % 2 else DIM, "CONNECTING"
        return RED, "OFFLINE %s" % span_words(self.v.quiet_for(now)) if self.v.at else "OFFLINE"

    def _sub(self, now):
        """The line under the title: uptime, or when it was last heard from."""
        st = self.v.state(now)
        r = self.v.r
        if st in ("online", "stale") and r:
            return uptime_words(int(r.get("uptime") or 0)), DIM
        if self.v.wall:
            return "LAST SEEN %s" % time.strftime("%H:%M", time.localtime(self.v.wall)), RED
        return ("ASKING %s" % self.host.upper())[:30], DIM

    def _numbers(self, now):
        """The readings as the views show them, greyed out once they're old."""
        r = self.v.r or {}
        live = self.v.state(now) in ("online", "stale")
        grey = (lambda c: c) if live else (lambda c: FAINT)
        cpu = r.get("cpu")
        ram, disk = r.get("ram") or (0, 0), r.get("disk") or (0, 0)
        net = r.get("net") or (None, None)
        wifi, eth = r.get("wifi"), r.get("eth")
        dbm = (wifi or {}).get("dbm")
        bars = 0 if not wifi else 1 if dbm is None else 4 if dbm >= -55 else 3 if dbm >= -67 else 2 if dbm >= -75 else 1
        fan = r.get("fan_rpm")
        return {
            "live": live, "grey": grey, "cpu": "%d%%" % round(cpu) if cpu is not None else "--",
            "cpu_v": cpu or 0, "ghz": "%.1f GHZ" % (r["mhz"] / 1000) if r.get("mhz") else "-- GHZ",
            "temp": r.get("temp"), "ssd_temp": r.get("ssd_temp"),
            "fan": "FAN %d RPM" % fan if fan else None,
            "ram": ram, "disk": disk,
            "ram_s": "%.1f / %.1f GB" % (gb(ram[0]), gb(ram[1])) if ram[1] else "--",
            "disk_s": "%.0f / %.0f GB" % (gb(disk[0]), gb(disk[1])) if disk[1] else "--",
            "down": rate(net[0]) if live else "--", "up": rate(net[1]) if live else "--",
            "bars": bars, "wired": bool(eth) and not wifi,
            "screen": r.get("screen"),
        }

    def _screen_name(self, n):
        name = n["screen"]
        if not name or not n["live"]:
            return "?", FAINT
        title, _, _, col, _ = catalog.entry(name)
        return title, col

    def _thumb(self, name):
        if name not in self.thumbs:
            path = catalog.thumb_path(name)
            try:
                self.thumbs[name] = pygame.image.load(path).convert() if path else None
            except pygame.error:
                self.thumbs[name] = None
        return self.thumbs[name]

    def _problem_lines(self, chars):
        if not self.v.problem:
            return []
        return wrap(self.v.problem[1], chars)[:2]

    # ---- A: card
    def draw_card(self, pen, now, level, words):
        n = self._numbers(now)
        g, W_ = n["grey"], 300
        pen.text("PITOWER", 16, 16, TEXT, 3)
        dcol, status = self._status(now)
        sw = pen.text(status, W_ - 16, 21, dcol, 2, "tiny", "right")
        pen.dot(W_ - 16 - sw - 12, 25, dcol, 4)
        sub, scol = self._sub(now)
        pen.text(sub, 16, 46, scol, 2, "tiny")
        pen.line(FAINT, (16, 66), (W_ - 16, 66))

        pen.text("CPU", 16, 78, DIM, 2, "tiny")
        pen.text("TEMP", 158, 78, DIM, 2, "tiny")
        pen.text(n["cpu"], 16, 94, g(TEXT), 4)
        pen.temp(158, 94, n["temp"], g(temp_col(n["temp"])), 4)
        pen.text(n["ghz"], 16, 128, DIM, 2, "tiny")
        if n["fan"]:
            pen.text(n["fan"], 158, 128, DIM, 2, "tiny")
        elif self.v.peak is not None:
            w = pen.text("PEAK ", 158, 128, DIM, 2, "tiny")
            pen.temp(158 + w, 128, self.v.peak, DIM, 2, "tiny")
        pen.spark(16, 146, 126, 32, self.v.cpu, g(CYAN), 0, 100)
        pen.spark(158, 146, 126, 32, self.v.temp, g(temp_col(n["temp"])), 25, 90)

        pen.chip(16, 192, W_ - 32, 30, "HEALTH", words, LEVEL_COL[level])

        pen.text("RAM", 16, 236, DIM, 2, "tiny")
        pen.text(n["ram_s"], W_ - 16, 236, g(TEXT), 2, "tiny", "right")
        pen.bar(16, 250, W_ - 32, 7, n["ram"][0] / max(1, n["ram"][1]), g(VIOLET))
        pen.text("SSD", 16, 266, DIM, 2, "tiny")
        w = pen.temp(W_ - 16, 266, n["ssd_temp"], g(TEXT), 2, "tiny", "right") if n["ssd_temp"] is not None else 0
        pen.text(n["disk_s"] + ("  " if w else ""), W_ - 16 - w, 266, g(TEXT), 2, "tiny", "right")
        full = n["disk"][0] / max(1, n["disk"][1])
        pen.bar(16, 280, W_ - 32, 7, full, g(GREEN if full < 0.9 else AMBER if full < 0.95 else RED))

        pen.text("v", 16, 298, g(CYAN), 2)
        pen.text(n["down"], 32, 300, g(TEXT), 2, "tiny")
        pen.text("^", 128, 298, g(PINK), 2)
        pen.text(n["up"], 144, 300, g(TEXT), 2, "tiny")
        if n["wired"]:
            pen.text("WIRED", W_ - 16, 300, g(CYAN), 2, "tiny", "right")
        else:
            pen.wifi(W_ - 36, 296, n["bars"], g(CYAN))

        pen.line(FAINT, (16, 322), (W_ - 16, 322))
        lines = self._problem_lines(33) if not n["live"] else []
        if lines:
            for i, line in enumerate(lines):
                pen.text(line, 16, 336 + i * 16, RED, 2, "tiny")
        else:
            pen.text("CASE SCREEN", 16, 334, DIM, 2, "tiny")
            title, col = self._screen_name(n)
            pen.text(title, 16, 352, col, 2, pen.fit(title, W_ - 32))

    # ---- B: strip
    def draw_strip(self, pen, now, level, words):
        n = self._numbers(now)
        g = n["grey"]
        segs = STRIP_SEGS
        x = 0
        top, val = 10, 26

        def sep(x):
            pen.line(FAINT, (x, 10), (x, 42))
        dcol, status = self._status(now)
        pen.dot(x + 18, 26, dcol, 4)
        pen.text("PITOWER", x + 32, top, TEXT, 2)
        sub, scol = self._sub(now) if n["live"] else (status, RED if dcol == RED else DIM)
        pen.text(sub[:17], x + 32, val + 4, scol, 2, "tiny")
        x += segs[0]
        sep(x)
        pen.text("CPU", x + 12, top, DIM, 2, "tiny")
        pen.text(n["cpu"], x + 12, val, g(TEXT), 2)
        pen.spark(x + 66, 14, 78, 26, self.v.cpu, g(CYAN), 0, 100)
        x += segs[1]
        sep(x)
        pen.text("TEMP", x + 12, top, DIM, 2, "tiny")
        pen.temp(x + 12, val, n["temp"], g(temp_col(n["temp"])), 2)
        pen.spark(x + 76, 14, 78, 26, self.v.temp, g(temp_col(n["temp"])), 25, 90)
        x += segs[2]
        sep(x)
        for label, (used, total), col in (("RAM", n["ram"], VIOLET), ("SSD", n["disk"], GREEN)):
            pen.text(label, x + 12, top, DIM, 2, "tiny")
            if total:
                fmt = "%.1f/%.1fG" if label == "RAM" else "%.0f/%.0fG"
                pen.text(fmt % (gb(used), gb(total)), x + segs[3] - 12, top, g(TEXT), 2, "tiny", "right")
            frac = used / max(1, total)
            if label == "SSD":
                col = GREEN if frac < 0.9 else AMBER if frac < 0.95 else RED
            pen.bar(x + 12, val + 6, segs[3] - 24, 7, frac, g(col))
            x += segs[3]
            sep(x)
        pen.text("v", x + 12, top - 2, g(CYAN), 2)
        pen.text(n["down"], x + 28, top, g(TEXT), 2, "tiny")
        pen.text("^", x + 12, val + 2, g(PINK), 2)
        pen.text(n["up"], x + 28, val + 4, g(TEXT), 2, "tiny")
        x += segs[5]
        sep(x)
        pen.text("HEALTH", x + 12, top, DIM, 2, "tiny")
        f = pen.fit(words, segs[6] - 20)
        pen.text(words, x + 12, val + (0 if f == "big" else 4), LEVEL_COL[level], 2, f)
        x += segs[6]
        sep(x)
        if not n["live"] and self.v.problem:
            pen.text("PROBLEM", x + 12, top, DIM, 2, "tiny")
            pen.text(self.v.problem[0], x + 12, val + 4, RED, 2, "tiny")
        else:
            pen.text("CASE SCREEN", x + 12, top, DIM, 2, "tiny")
            title, col = self._screen_name(n)
            pen.text(title, x + 12, val + (0 if pen.fit(title, segs[7] - 24) == "big" else 4), col, 2,
                     pen.fit(title, segs[7] - 24))

    # ---- C: case mirror
    def draw_mirror(self, pen, now, level, words):
        n = self._numbers(now)
        g, s = n["grey"], pen.s
        case = pen.r(16, 16, 178, 298)
        pygame.draw.rect(s, (24, 26, 34), case, border_radius=pen.p(12))
        pygame.draw.rect(s, (64, 68, 84), case, max(1, pen.p(1)), border_radius=pen.p(12))
        scr = pen.r(30, 30, 150, 200)
        fresh = self.v.picture is not None and now - self.v.picture_at < 4 and n["live"]
        pic = self.v.picture if fresh else None
        if pic is None and n["screen"]:
            pic = self._thumb(n["screen"])
        if pic is not None:
            shown = pygame.transform.smoothscale(pic, scr.size)
            if not fresh:
                shown.fill((70, 70, 80), special_flags=pygame.BLEND_RGB_MULT)
            s.blit(shown, scr)
        else:
            s.fill((6, 7, 12), scr)
        pygame.draw.rect(s, (0, 0, 0), scr, max(1, pen.p(2)))
        if not n["live"]:
            pen.text("NO SIGNAL", 105, 123, RED, 2, align="center")
        elif not fresh:
            pen.text("NOT LIVE", 105, 210, DIM, 2, "tiny", "center")
        leds = self.v.leds if fresh else None
        for i in range(35):
            lx = 34 + i * 142 / 34
            if leds:
                c = tuple(int(255 * (leds[i * 3 + k] / 255) ** (1 / 2.2)) for k in range(3))
            else:
                c = (36, 40, 52)
            if leds and max(c) > 40:
                pen.dot(lx, 254, c, 1.6)
            else:
                pygame.draw.circle(s, c, (pen.p(lx), pen.p(254)), max(1, pen.p(1.6)))
        title, col = self._screen_name(n)
        pen.text(title, 105, 278, col, 2, "tiny", "center")

        sx, sw = 212, 452 - 212 - 16
        pen.text("PITOWER", sx, 18, TEXT, 3)
        dcol, status = self._status(now)
        pen.dot(sx + sw - 6, 28, dcol, 5)
        sub, scol = self._sub(now) if n["live"] else (status, RED if dcol == RED else DIM)
        pen.text(sub, sx, 48, scol, 2, "tiny")
        y = 72
        pen.text("CPU", sx, y, DIM, 2, "tiny")
        pen.text("%s  %s" % (n["cpu"], n["ghz"]), sx + sw, y, g(TEXT), 2, "tiny", "right")
        pen.spark(sx, y + 14, sw, 26, self.v.cpu, g(CYAN), 0, 100)
        y += 52
        pen.text("TEMP", sx, y, DIM, 2, "tiny")
        pen.temp(sx + sw, y, n["temp"], g(temp_col(n["temp"])), 2, "tiny", "right")
        pen.spark(sx, y + 14, sw, 26, self.v.temp, g(temp_col(n["temp"])), 25, 90)
        y += 52
        pen.chip(sx, y, sw, 28, "HEALTH", words, LEVEL_COL[level])
        y += 40
        lines = self._problem_lines(27) if not n["live"] else []
        if lines:
            for i, line in enumerate(lines):
                pen.text(line, sx, y + 4 + i * 16, RED, 2, "tiny")
            return
        pen.text("RAM", sx, y, DIM, 2, "tiny")
        pen.text(n["ram_s"], sx + sw, y, g(TEXT), 2, "tiny", "right")
        pen.bar(sx, y + 14, sw, 6, n["ram"][0] / max(1, n["ram"][1]), g(VIOLET))
        y += 28
        pen.text("SSD", sx, y, DIM, 2, "tiny")
        pen.text(n["disk_s"], sx + sw, y, g(TEXT), 2, "tiny", "right")
        full = n["disk"][0] / max(1, n["disk"][1])
        pen.bar(sx, y + 14, sw, 6, full, g(GREEN if full < 0.9 else AMBER if full < 0.95 else RED))
        y += 30
        pen.text("v", sx, y, g(CYAN), 2)
        pen.text(n["down"], sx + 16, y + 2, g(TEXT), 2, "tiny")
        pen.text("^", sx + 112, y, g(PINK), 2)
        pen.text(n["up"], sx + 128, y + 2, g(TEXT), 2, "tiny")

    def _edit_box(self, pen, t):
        s = pen.s
        shade = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        shade.fill((6, 8, 16, 230))
        s.blit(shade, (0, 0))
        cur = "_" if int(t * 2) % 2 else " "
        if self.view == "strip":
            pen.text("PI ADDRESS:", 16, 10, AMBER, 2, "tiny")
            pen.text(self.editing + cur, 120, 8, TEXT, 2)
            pen.text("ENTER SAVES   ESC CANCELS", 16, 30, DIM, 2, "tiny")
            return
        W_ = SIZES[self.view][0]
        pen.text("PI ADDRESS", 16, 40, AMBER, 2, "tiny")
        pen.text(self.editing + cur, 16, 60, TEXT, 2, pen.fit(self.editing + cur, W_ - 32))
        for i, line in enumerate(wrap("THE PI'S SSH HOST NAME, LIKE PI@RASPBERRYPI.LOCAL. "
                                      "SHARED WITH PITOWER LAUNCHER.", 33)):
            pen.text(line, 16, 90 + i * 14, DIM, 2, "tiny")
        pen.text("ENTER SAVES   ESC CANCELS", 16, 140, DIM, 2, "tiny")


def single_instance():
    """False if a monitor is already running (Windows)."""
    if not WINDOWS:
        return True
    single_instance.handle = kernel32.CreateMutexW(None, False, "Local\\PiTowerMonitor")
    return kernel32.GetLastError() != 183                   # ERROR_ALREADY_EXISTS


def main():
    if "--startup" in sys.argv[:-1]:
        on = sys.argv[sys.argv.index("--startup") + 1] == "on"
        ok = set_startup(on)
        print("Start with Windows: %s" % ("on" if startup_enabled() else "off") if ok else "couldn't change it")
        return
    if not single_instance():
        return
    App().run()


if __name__ == "__main__":
    main()
