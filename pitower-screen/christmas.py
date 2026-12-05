"""Christmas stats panel: the stock panel's numbers plus a few extras, under twinkling lights and snow."""
import datetime as dt
import glob
import math
import random
import re
import socket
import subprocess
import time

import numpy as np
import psutil
from PIL import Image, ImageDraw

from common import LED_COUNT, H, W, Snow, add_sprite, finish, font, stock, vgradient

GOLD, RED, GREEN = (244, 201, 93), (214, 40, 57), (70, 200, 110)
WHITE, DIM, ICE = (238, 244, 255), (150, 178, 190), (170, 210, 255)
PANEL, EDGE = (10, 30, 24, 222), (201, 162, 39, 150)
BULBS = ((255, 64, 64), (255, 196, 64), (64, 230, 110), (80, 150, 255), (255, 96, 200))
# The same five bulbs as LED levels, in the warmer tones of old painted-glass bulbs.
VINTAGE = np.array([(1.0, 0.09, 0.02), (1.0, 0.42, 0.03), (0.12, 0.72, 0.10), (0.10, 0.22, 1.0), (1.0, 0.14, 0.40)],
                   np.float32)
FPS = 15
DIV_X = 156          # divider between the Wi-Fi and network-speed halves of the third panel


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def countdown(today=None):
    today = today or dt.date.today()
    xmas = dt.date(today.year, 12, 25)
    if today == xmas:
        return "Ho ho ho! Have a merry one"
    if today == xmas - dt.timedelta(days=1):
        return "It's Christmas Eve!"
    if today > xmas:
        n = (dt.date(today.year + 1, 1, 1) - today).days
        return f"{n} day{'s' if n != 1 else ''} to the New Year"
    return f"{(xmas - today).days} days until Christmas"


def fit(d, text, name, sizes, width):
    """(text, font): the largest of `sizes` that fits `width`, else the smallest with the text cut short."""
    for s in sizes:
        if d.textlength(text, font=font(name, s)) <= width:
            return text, font(name, s)
    f = font(name, sizes[-1])
    while len(text) > 1 and d.textlength(text + "…", font=f) > width:
        text = text[:-1]
    return text.rstrip() + "…", f


def rate(bps):
    for unit, size in (("MB/s", 1 << 20), ("KB/s", 1 << 10)):
        if bps >= size:
            return f"{bps / size:.1f} {unit}"
    return f"{bps:.0f} B/s"


class Extras:
    """Bits the stock panel doesn't show."""

    def __init__(self):
        self.nvme = next((h for h in glob.glob("/sys/class/hwmon/hwmon*") if _read(h + "/name") == "nvme"), None)
        self._wifi, self._wifi_at = None, -1e9

    def ssd_temp(self):
        v = _read(self.nvme + "/temp1_input") if self.nvme else None
        return int(v) / 1000 if v else None

    @staticmethod
    def uptime():
        s = int(float((_read("/proc/uptime") or "0").split()[0]))
        d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
        return f"up {d}d {h}h" if d else f"up {h}h {m}m" if h else f"up {m}m"

    @staticmethod
    def ip():
        addrs = psutil.net_if_addrs()
        for name in ("eth0", "wlan0", *addrs):
            for a in addrs.get(name, ()):
                if a.family == socket.AF_INET and not a.address.startswith("127."):
                    return a.address
        return "no network"

    def wifi(self):
        """{'ssid', 'ghz', 'channel', 'dbm', 'mbps'} for wlan0, or None when it isn't connected; refreshed every 10 s."""
        if time.monotonic() - self._wifi_at > 10:
            self._wifi_at = time.monotonic()
            try:
                out = subprocess.run(["/usr/sbin/iw", "dev", "wlan0", "link"], capture_output=True,
                                     text=True, timeout=3).stdout
            except (OSError, subprocess.SubprocessError):
                out = ""
            ssid = re.search(r"^\s*SSID: (.*)$", out, re.M)
            if not ssid:
                self._wifi = None
            else:
                num = lambda pat: (lambda m: float(m.group(1)) if m else None)(re.search(pat, out))  # noqa: E731
                freq = num(r"freq: ([\d.]+)")
                if freq is None:
                    ghz, ch = None, None
                elif freq < 3000:
                    ghz, ch = "2.4", round((freq - 2407) / 5) if freq != 2484 else 14
                elif freq < 5925:
                    ghz, ch = "5", round((freq - 5000) / 5)
                else:
                    ghz, ch = "6", round((freq - 5950) / 5)
                self._wifi = {"ssid": ssid.group(1).strip(), "ghz": ghz, "channel": ch,
                              "dbm": num(r"signal: (-?\d+)"), "mbps": num(r"tx bitrate: ([\d.]+)")}
        return self._wifi


class Garland:
    """A wire of bulbs along the top edge; the bulbs twinkle."""

    ANCHORS = (-24, 56, 136, 216, 296)

    def __init__(self):
        xs = range(8, W, 16)
        self.bulbs = [(x, int(self.wire_y(x)) + 7, BULBS[i % len(BULBS)]) for i, x in enumerate(xs)]
        rng = np.random.default_rng(5)
        self.speed = rng.uniform(1.5, 4.0, len(self.bulbs))
        self.phase = rng.uniform(0, 2 * np.pi, len(self.bulbs))
        self.sprites = {c: self._sprite(c) for c in BULBS}

    def wire_y(self, x):
        for a, b in zip(self.ANCHORS, self.ANCHORS[1:]):
            if a <= x <= b:
                u = (x - a) / (b - a)
                return 3 + 52 * u * (1 - u)        # 13 px of sag mid-span
        return 3

    def draw_static(self, d):
        d.line([(x, self.wire_y(x)) for x in range(0, W + 1, 2)], fill=(24, 70, 38, 255), width=2)
        for x, y, _ in self.bulbs:
            d.rectangle((x - 2, y - 7, x + 2, y - 4), fill=(70, 80, 70, 255))   # socket

    @staticmethod
    def _sprite(c):
        r = 9
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        core = np.clip(1.25 - np.hypot(xx / 2.6, yy / 3.4), 0, 1) ** 0.8     # bulb, a little taller than wide
        glow = np.exp(-(xx ** 2 + yy ** 2) / (2 * 4.2 ** 2)) * 0.55
        c = np.array(c, np.float32)
        return core[..., None] * (c * 0.6 + 255 * 0.4) + glow[..., None] * c

    def gains(self, t):
        """Each bulb's brightness at time t: it never quite goes out, like an old twinkle bulb."""
        return 0.25 + 0.75 * (0.5 + 0.5 * np.sin(t * self.speed + self.phase)) ** 2

    def draw(self, f, t):
        for (x, y, c), g in zip(self.bulbs, self.gains(t)):
            add_sprite(f, self.sprites[c], x, y, g)


def _wreath():
    s, c = 74, 37
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rnd = random.Random(9)
    greens = [(18, 96, 52), (26, 128, 66), (14, 80, 44), (44, 150, 78), (20, 110, 60)]
    for _ in range(420):
        a, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(21, 30)
        x, y = c + r * math.cos(a), c + r * math.sin(a)
        ang, ln = a + math.pi / 2 + rnd.uniform(-0.9, 0.9), rnd.uniform(3, 6)
        d.line((x, y, x + ln * math.cos(ang), y + ln * math.sin(ang)), fill=rnd.choice(greens) + (255,), width=2)
    for deg in (205, 335):                                  # berry clusters
        a = math.radians(deg)
        for ox, oy in ((0, 0), (4, 1), (2, 4)):
            bx, by = c + 26 * math.cos(a) + ox - 2, c + 26 * math.sin(a) + oy - 2
            d.ellipse((bx - 2.4, by - 2.4, bx + 2.4, by + 2.4), fill=(205, 28, 40, 255))
            d.point((bx - 1, by - 1), fill=(255, 160, 160, 255))
    return im


def _bow():
    im = Image.new("RGBA", (30, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    red, dark = (204, 26, 40, 255), (120, 10, 22, 255)
    for poly in ([(15, 8), (3, 2), (4, 14)], [(15, 8), (27, 2), (26, 14)],
                 [(13, 10), (8, 23), (12, 22)], [(17, 10), (22, 23), (18, 22)]):
        d.polygon(poly, fill=red, outline=dark)
    d.ellipse((12, 5, 18, 11), fill=(230, 50, 60, 255), outline=dark)
    return im


def _holly():
    """Two spiky leaves and three small berries."""
    im = Image.new("RGBA", (30, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    leaf, vein = (40, 140, 66, 255), (18, 84, 40, 255)
    left = [(15, 8), (12, 4), (10, 6), (7, 2), (5, 5), (1, 3), (2, 8), (0, 11), (4, 11), (5, 15), (9, 12), (12, 14)]
    d.polygon(left, fill=leaf, outline=vein)
    d.polygon([(30 - x, y) for x, y in left], fill=leaf, outline=vein)
    d.line((3, 8, 14, 9), fill=vein)
    d.line((27, 8, 16, 9), fill=vein)
    for bx, by in ((13.5, 9), (16.5, 9), (15, 12)):
        d.ellipse((bx - 2, by - 2, bx + 2, by + 2), fill=(220, 32, 44, 255))
        d.point((int(bx) - 1, int(by) - 1), fill=(255, 175, 175, 255))
    return im


def candy_bar(img, x, y, w, h, frac):
    """Track plus a red-and-white striped fill, both with rounded ends."""
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=(24, 48, 38, 255))
    frac = max(0.0, min(1.0, frac or 0.0))
    u = max(h, int(round(w * frac))) if frac > 0 else 0
    if not u:
        return
    yy, xx = np.mgrid[0:h + 1, 0:u + 1]
    red = (((xx + yy) // 4) % 2 == 0)[..., None]
    stripes = np.where(red, np.array(RED + (255,)), np.array((246, 246, 246, 255))).astype(np.uint8)
    mask = Image.new("L", (u + 1, h + 1), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, u, h), radius=h // 2, fill=255)
    img.paste(Image.fromarray(stripes, "RGBA"), (x, y), mask)


class Christmas:
    period = 1.0 / FPS

    def __init__(self):
        stock.init_network_speed()
        self.extras = Extras()
        self.garland = Garland()
        self.wreath, self.bow, self.holly = _wreath(), _bow(), _holly()
        self.bg = vgradient([(0, (6, 12, 28)), (H, (4, 24, 18))])
        self.snow = Snow(55, fps=FPS, seed=21)
        self.next_stats = -1.0
        self.led_bulb = np.arange(LED_COUNT) % len(self.garland.bulbs)
        self.led_colour = VINTAGE[np.arange(LED_COUNT) % len(BULBS)]     # bulb i's colour is BULBS[i % 5]

    def _panel(self, img, box):
        ImageDraw.Draw(img).rounded_rectangle(box, radius=9, fill=PANEL, outline=EDGE, width=1)
        img.alpha_composite(self.holly, (box[0] - 3, box[1] - 7))

    @staticmethod
    def _label(d, xy, text, anchor="lm"):
        d.text(xy, text, fill=GOLD, font=font("round-bold", 11), anchor=anchor)

    def _connection(self, d, w):
        """Left part of the third panel: network name, band, channel and signal."""
        x0, x1 = 16, DIV_X - 8
        if w is None and _read("/sys/class/net/eth0/operstate") == "up":
            self._label(d, (x0, 226), "ETHERNET")
            d.text((x0, 241), "Wired", fill=WHITE, font=font("round-bold", 13), anchor="lm")
            speed = _read("/sys/class/net/eth0/speed")
            d.text((x0, 254), f"{speed} Mb/s" if speed and speed.isdigit() else "link up",
                   fill=DIM, font=font("round", 10), anchor="lm")
            return
        self._label(d, (x0, 226), "WI-FI")
        if w is None:
            d.text((x0, 241), "Not connected", fill=DIM, font=font("round-bold", 13), anchor="lm")
            return

        # Signal bars just right of the label, bottoms level with the label's baseline
        dbm = w["dbm"]
        level = 0 if dbm is None else 4 if dbm >= -55 else 3 if dbm >= -67 else 2 if dbm >= -75 else 1
        bx = x0 + d.textlength("WI-FI", font=font("round-bold", 11)) + 6
        for i in range(4):
            h = 3 + 2 * i
            d.rectangle((bx + i * 4, 230 - h, bx + i * 4 + 2, 230), fill=GOLD + (255,) if i < level else (60, 80, 70, 255))
        if w["mbps"]:
            d.text((x1, 226), f"{w['mbps']:.0f} Mb/s", fill=DIM, font=font("round", 10), anchor="rm")

        text, f = fit(d, w["ssid"] or "(hidden network)", "round-bold", (13, 12, 11, 10, 9), x1 - x0)
        d.text((x0, 241), text, fill=WHITE, font=f, anchor="lm")
        bits = [f"{w['ghz']} GHz" if w["ghz"] else None, f"ch {w['channel']}" if w["channel"] else None,
                f"{dbm:.0f} dBm" if dbm is not None else None]
        text, f = fit(d, " · ".join(b for b in bits if b), "round", (10, 9), x1 - x0)
        d.text((x0, 254), text, fill=DIM, font=f, anchor="lm")

    def _render_fg(self):
        cpu, mem = stock.get_cpu_info(), stock.get_memory_info()
        disk, net = stock.get_disk_info("/"), stock.get_network_speed()
        ex = self.extras
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        self.garland.draw_static(d)

        # Title and countdown
        d.text((121, 45), "Merry Christmas", fill=(0, 0, 0, 170), font=font("script", 30), anchor="mm")
        d.text((120, 44), "Merry Christmas", fill=GOLD, font=font("script", 30), anchor="mm")
        sub, flake, fs = countdown(), "❄", font("sans", 11)
        sw = d.textlength(sub, font=font("round", 12))
        d.text((120, 67), sub, fill=WHITE, font=font("round", 12), anchor="mm")
        d.text((120 - sw / 2 - 9, 67), flake, fill=ICE, font=fs, anchor="mm")
        d.text((120 + sw / 2 + 9, 67), flake, fill=ICE, font=fs, anchor="mm")

        # CPU: wreath gauge plus temperatures and clock
        self._panel(img, (6, 78, 234, 146))
        cx, cy = 44, 112
        img.alpha_composite(self.wreath, (cx - 37, cy - 37))
        pct = cpu["usage"] if isinstance(cpu["usage"], (int, float)) else 0
        if pct > 0:
            end = -90 + 3.6 * max(pct, 2)
            d.arc((cx - 29, cy - 29, cx + 29, cy + 29), -90, end, fill=(70, 46, 0, 255), width=7)
            d.arc((cx - 28, cy - 28, cx + 28, cy + 28), -90, end, fill=GOLD + (255,), width=5)
        img.alpha_composite(self.bow, (cx - 15, cy + 20))
        d.text((cx, cy - 3), f"{pct:.0f}%", fill=WHITE, font=font("round-bold", 15), anchor="mm")
        d.text((cx, cy + 10), "CPU", fill=GOLD, font=font("round-bold", 8), anchor="mm")
        ssd = ex.ssd_temp()
        rows = (("CPU TEMP", f"{cpu['temp']:.1f}°C" if cpu["temp"] != "N/A" else "–"),
                ("CPU CLOCK", f"{cpu['freq']:.0f} MHz" if cpu["freq"] != "N/A" else "–"),
                ("SSD TEMP", f"{ssd:.0f}°C" if ssd is not None else "–"))
        for i, (label, value) in enumerate(rows):
            y = 94 + i * 19
            self._label(d, (92, y), label)
            d.text((226, y), value, fill=WHITE, font=font("round", 14), anchor="rm")

        # Memory and storage as candy canes
        self._panel(img, (6, 150, 234, 210))
        used_disk = disk["total"] - disk["free"] if disk["total"] != "N/A" else None
        for i, (label, value, frac) in enumerate((
                ("RAM", f"{mem['used']:.1f} / {mem['total']:.1f} GB", mem["percent"] / 100 if mem["percent"] != "N/A" else 0),
                ("SSD", f"{used_disk:.0f} / {disk['total']:.0f} GB" if used_disk is not None else "–",
                 disk["percent"] / 100 if disk["percent"] != "N/A" else 0))):
            y = 162 + i * 26
            self._label(d, (16, y), label)
            d.text((224, y), value, fill=WHITE, font=font("round", 12), anchor="rm")
            candy_bar(img, 16, y + 8, 208, 7, frac)

        # Wi-Fi and network speed
        self._panel(img, (6, 214, 234, 262))
        self._connection(d, ex.wifi())
        d.line((DIV_X, 222, DIV_X, 254), fill=EDGE, width=1)
        self._label(d, (DIV_X + 8, 226), "NET")
        for i, (arrow, col, val) in enumerate((("↑", RED, net.get("upload", 0)), ("↓", GREEN, net.get("download", 0)))):
            y = 241 + i * 13
            d.text((DIV_X + 8, y), arrow, fill=col, font=font("sans", 11), anchor="lm")
            text, f = fit(d, rate(val), "round", (12, 11, 10), 226 - (DIV_X + 20))
            d.text((226, y), text, fill=WHITE, font=f, anchor="rm")

        # Clock, date, uptime, address
        self._panel(img, (6, 266, 234, 316))
        now = dt.datetime.now()
        d.text((16, 292), now.strftime("%H:%M"), fill=WHITE, font=font("round-bold", 32), anchor="lm")
        d.text((226, 279), now.strftime("%a, %b %-d"), fill=GOLD, font=font("round-bold", 13), anchor="rm")
        d.text((226, 294), ex.uptime(), fill=DIM, font=font("round", 11), anchor="rm")
        d.text((226, 307), ex.ip(), fill=DIM, font=font("round", 11), anchor="rm")

        a = np.asarray(img, np.float32)
        alpha = a[..., 3:4] / 255.0
        self.fg_premul, self.fg_inv = a[..., :3] * alpha, 1.0 - alpha

    def frame(self, t):
        if t >= self.next_stats:
            self._render_fg()
            self.next_stats = t + 2.0
        f = self.bg.copy()
        self.snow.step()
        self.snow.draw(f)
        f = f * self.fg_inv + self.fg_premul
        self.garland.draw(f, t)
        return finish(f)

    def leds(self, t):
        """LED i twinkles with bulb i on screen (wrapping round the 15 bulbs), in the same colour.
        As a bulb dims it also warms, the way a filament does."""
        g = self.garland.gains(t)[self.led_bulb][:, None]
        warm = np.concatenate([np.ones_like(g), 0.75 + 0.25 * g, 0.55 + 0.45 * g], axis=1)
        return self.led_colour * g ** 1.5 * warm
