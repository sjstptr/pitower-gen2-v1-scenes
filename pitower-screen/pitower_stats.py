#!/usr/bin/python3
"""The PiTower's vital signs as JSON, for PiTower Monitor on a PC (pc/monitor.pyw) or a look by hand.

    pitower-stats            one reading, as indented JSON
    pitower-stats --watch    a reading a second, one JSON object a line, until its input closes

A reading: CPU load, clock and temperature, the firmware's throttling flags (vcgencmd get_throttled),
memory and SSD use, the SSD's temperature, the fan, network speeds, Wi-Fi or Ethernet, the address, uptime
and the scene on the case screen.

With --watch, a line `mirror N` on its input also sends the case screen and LEDs up to N times a second
(`mirror 0` stops), as {"frame": base64 JPEG, "leds": base64 RGB bytes} lines between the readings. The
screen service shares them through /run/pitower-screen while someone is watching (Mirror in screen.py).

Runs as any user and needs nothing but psutil (and numpy and Pillow for the mirror). Every line is ASCII,
whatever the Pi's language setting.
"""
import base64
import glob
import io
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time

import psutil

STATE_DIR = "/var/lib/pitower-screen"
MIRROR_DIR = "/run/pitower-screen"
W, H, LEDS = 240, 320, 35
MAX_FPS = 15


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except (OSError, UnicodeDecodeError):
        return None


def _num(path, scale=1.0):
    v = _read(path)
    try:
        return float(v) / scale
    except (TypeError, ValueError):
        return None


def _hwmon(name):
    return next((h for h in sorted(glob.glob("/sys/class/hwmon/hwmon*")) if _read(h + "/name") == name), None)


class Stats:
    def __init__(self):
        self.nvme, self.fan = _hwmon("nvme"), _hwmon("pwmfan")
        self.model = (_read("/proc/device-tree/model") or "").rstrip("\x00")
        self.cache = {}
        psutil.cpu_percent(None)
        self.net_prev, self.net_at = self._net(), time.monotonic()

    def _every(self, name, seconds, fn):
        """fn(), at most once every `seconds` (vcgencmd and iw are separate programs)."""
        value, at = self.cache.get(name, (None, -1e9))
        if time.monotonic() - at >= seconds:
            try:
                value = fn()
            except Exception:
                value = None
            self.cache[name] = (value, time.monotonic())
        return value

    @staticmethod
    def _net():
        c = psutil.net_io_counters(pernic=True)
        return (sum(v.bytes_recv for k, v in c.items() if k != "lo"),
                sum(v.bytes_sent for k, v in c.items() if k != "lo"))

    @staticmethod
    def throttled():
        """vcgencmd's flags: bits 0-3 are happening now (under-voltage, clock capped, throttled, soft
        temperature limit), bits 16-19 have happened since the Pi started."""
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=3).stdout
        m = re.search(r"0x([0-9a-fA-F]+)", out)
        return int(m.group(1), 16) if m else None

    @staticmethod
    def wifi():
        """{ssid, ghz, channel, dbm, mbps} for wlan0, or None when it isn't connected."""
        out = subprocess.run(["/usr/sbin/iw", "dev", "wlan0", "link"], capture_output=True, text=True,
                             timeout=3).stdout
        ssid = re.search(r"^\s*SSID: (.*)$", out, re.M)
        if not ssid:
            return None

        def num(pat):
            m = re.search(pat, out)
            return float(m.group(1)) if m else None
        freq = num(r"freq: ([\d.]+)")
        if freq is None:
            ghz, ch = None, None
        elif freq < 3000:
            ghz, ch = "2.4", round((freq - 2407) / 5) if freq != 2484 else 14
        elif freq < 5925:
            ghz, ch = "5", round((freq - 5000) / 5)
        else:
            ghz, ch = "6", round((freq - 5950) / 5)
        return {"ssid": ssid.group(1).strip(), "ghz": ghz, "channel": ch,
                "dbm": num(r"signal: (-?\d+)"), "mbps": num(r"tx bitrate: ([\d.]+)")}

    @staticmethod
    def eth():
        if _read("/sys/class/net/eth0/operstate") != "up":
            return None
        speed = _read("/sys/class/net/eth0/speed")
        return {"mbps": int(speed) if speed and speed.isdigit() else None}

    @staticmethod
    def ip():
        addrs = psutil.net_if_addrs()
        for name in ("eth0", "wlan0", *addrs):
            for a in addrs.get(name, ()):
                if a.family == socket.AF_INET and not a.address.startswith("127."):
                    return a.address
        return None

    def reading(self):
        now = time.monotonic()
        rx, tx = self._net()
        dt = max(1e-3, now - self.net_at)
        down, up = (rx - self.net_prev[0]) / dt, (tx - self.net_prev[1]) / dt
        self.net_prev, self.net_at = (rx, tx), now
        vm, du = psutil.virtual_memory(), psutil.disk_usage("/")
        cpu_dir = "/sys/devices/system/cpu/cpu0/cpufreq/"
        fan = _num(self.fan + "/fan1_input") if self.fan else None
        return {
            "v": 1, "host": socket.gethostname(), "model": self.model, "time": round(time.time(), 1),
            "uptime": int(float((_read("/proc/uptime") or "0").split()[0])),
            "cpu": round(psutil.cpu_percent(None), 1),
            "mhz": _num(cpu_dir + "scaling_cur_freq", 1000), "mhz_max": _num(cpu_dir + "cpuinfo_max_freq", 1000),
            "temp": _num("/sys/class/thermal/thermal_zone0/temp", 1000),
            "load": [round(x, 2) for x in os.getloadavg()],
            "throttled": self._every("throttled", 5, self.throttled),
            "ram": [vm.total - vm.available, vm.total], "disk": [du.used, du.total],
            "ssd_temp": _num(self.nvme + "/temp1_input", 1000) if self.nvme else None,
            "fan_rpm": fan,
            "net": [max(0, round(down)), max(0, round(up))],
            "wifi": self._every("wifi", 10, self.wifi), "eth": self._every("eth", 10, self.eth),
            "ip": self._every("ip", 10, self.ip),
            "screen": _read(STATE_DIR + "/style"),
        }


class Mirror:
    """Asks the screen service for frames (by touching MIRROR_DIR/want) and turns each new one into a JPEG."""

    def __init__(self):
        self.fps = 0
        self.asked = self.next = 0.0
        self.seen = None

    def ask(self, now):
        if now - self.asked < 1.0:
            return
        self.asked = now
        path = os.path.join(MIRROR_DIR, "want")
        try:
            with open(path, "a"):
                pass
            os.utime(path, None)
        except OSError:
            pass                            # no screen service, or it predates the mirror: no frames

    def grab(self):
        path = os.path.join(MIRROR_DIR, "frame")
        try:
            st = os.stat(path)
            if st.st_mtime_ns == self.seen or time.time() - st.st_mtime > 3:
                return None
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            return None
        if len(data) < W * H * 2:
            return None
        self.seen = st.st_mtime_ns
        import numpy as np
        from PIL import Image
        v = np.frombuffer(data, ">u2", W * H).reshape(H, W).astype(np.uint16)
        r, g, b = (v >> 11) & 0x1F, (v >> 5) & 0x3F, v & 0x1F
        rgb = np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], -1).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(rgb).save(buf, "JPEG", quality=85)
        msg = {"frame": base64.b64encode(buf.getvalue()).decode("ascii")}
        leds = data[W * H * 2:W * H * 2 + LEDS * 3]
        if len(leds) == LEDS * 3:
            msg["leds"] = base64.b64encode(leds).decode("ascii")
        return msg


def emit(obj):
    sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def watch():
    stats, mirror = Stats(), Mirror()
    done = threading.Event()
    commands = []

    def listen():
        for line in sys.stdin:
            commands.append(line.split())
        done.set()                          # the PC hung up
    threading.Thread(target=listen, daemon=True).start()

    next_reading = time.monotonic() + 0.5   # give cpu_percent a moment to measure
    try:
        while not done.is_set():
            while commands:
                words = commands.pop(0)
                if len(words) == 2 and words[0] == "mirror":
                    try:
                        mirror.fps = max(0, min(MAX_FPS, int(words[1])))
                    except ValueError:
                        pass
            now = time.monotonic()
            if now >= next_reading:
                emit(stats.reading())
                next_reading = max(next_reading + 1.0, now + 0.5)
            wake = next_reading
            if mirror.fps:
                mirror.ask(now)
                if now >= mirror.next:
                    msg = mirror.grab()
                    if msg:
                        emit(msg)
                    mirror.next = now + 1.0 / mirror.fps
                wake = min(wake, mirror.next)
            done.wait(max(0.01, min(0.25, wake - time.monotonic())))
    except (BrokenPipeError, KeyboardInterrupt):
        pass


def main():
    if "--watch" in sys.argv[1:]:
        watch()
    else:
        stats = Stats()
        time.sleep(0.5)                     # for the CPU load and network speeds to measure over
        print(json.dumps(stats.reading(), indent=2))


if __name__ == "__main__":
    main()
