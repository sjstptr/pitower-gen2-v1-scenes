#!/usr/bin/python3
"""PiTower Gen2 front screen and case LEDs, with switchable scenes.

Scenes, in `screen-style next` order:
  info       Elecrow's stock stats panel; the LEDs run Elecrow's stock animation cycle
  christmas  the stock stats plus Wi-Fi/SSD/uptime extras under twinkling lights and snow;
             the LEDs twinkle like old coloured bulbs, in step with the lights on screen
  matrix     falling green code; green rain and flicker on the LEDs
  aurora     northern lights over a snowy treeline; the LEDs carry the curtains' colours
  swirl      a full-spectrum colour swirl; the LEDs show the colours on a ring round its centre
  overclock  OVERCLOCK, a shooter played with a gamepad; the LEDs react to the action. Start on a
             gamepad jumps into it from any other scene, and EXIT GAME on its title menu goes back
  overclock3d  OVERCLOCK: THIRD DIMENSION, the tunnel-flying sequel for twin-stick pads
  cacheprizes  OVERCLOCK: CACHE PRIZES, a twin-stick arena shooter on a game show, for one or two
             pads. Start on a pad opens whichever game was played last
  rootaccess OVERCLOCK: ROOT ACCESS, an isometric action RPG
  defragged  OVERCLOCK: DEFRAGGED, a falling-fragment puzzle game, for one or two pads
  frontsidebust  OVERCLOCK: FRONT SIDE BUST, a side-scrolling run-and-gun, drop-in co-op for two pads
  launcher   every game and scene as a card, picked with a gamepad: Select on a pad opens it from any
             scene, and so does LAUNCHER on each game's title menu. It isn't a stop for next and prev

A scene is a class with
  period     seconds between screen frames
  frame(t)   a 240x320 big-endian RGB565 array; t is seconds on a steady clock
  leds(t)    optional: a (35, 3) array of 0..1 levels for the case LEDs, scaled to Elecrow's
             brightness cap. Scenes without it get Elecrow's stock LED cycle.
To add one, write its module and list it in _styles(); `screen-style` picks up the new list. catalog.py
has the title, blurb and colour the launchers show for it, and thumbs/ its picture.

Pick a scene with `screen-style` (it writes /var/lib/pitower-screen/style); this program
notices the change within half a second.

While PiTower Monitor's case mirror is open (it touches /run/pitower-screen/want), the screen and
LEDs are shared in /run/pitower-screen/frame, up to ten times a second; see pitower_stats.py.

`screen.py --preview DIR [NAME ...]` renders sample frames and an LED timeline for each
scene to PNGs without touching the hardware.
"""
import logging
import os
import select
import struct
import sys
import threading
import time

import numpy as np
from PIL import Image, ImageDraw

from common import LED_COUNT, STOCK_DIR, H, W, stock, to_565, write_style

STATE_FILE = os.environ.get("SCREEN_STYLE_FILE", "/var/lib/pitower-screen/style")
LIST_FILE = os.path.join(os.path.dirname(STATE_FILE), "styles")     # read by screen-style
MIRROR_DIR = "/run/pitower-screen"                                   # the case mirror (see Mirror)
CASE_MCU = 0x2D
LED_PERIOD = 0.05                                                    # Elecrow's LED frame time
# The Pi 5's SPI clock is 200 MHz divided by an even number, so the stock driver's 40 MHz really runs
# at 33.3 MHz (37 ms a frame). 50 MHz (25 ms a frame) is inside the ST7789's 62.5 MHz rating.
# SCREEN_SPI_HZ=40000000 in /etc/default/pitower-screen puts the stock speed back.
SPI_HZ = int(os.environ.get("SCREEN_SPI_HZ", "50000000"))
log = logging.getLogger("pitower-screen")


class Screen:
    """Stock LCD driver for setup, plus a fast full-frame write.

    A full frame takes 25 ms to go out over SPI, which would leave a 30 fps scene only 8 ms of
    each frame to draw in. So frames are sent from a thread of their own (spidev lets other Python
    run while it writes): show() hands the frame over and returns, and the scene draws the next
    one while this one is going out. show() only waits if the previous frame hasn't finished."""

    def __init__(self):
        import LCD_2inch8
        self.disp = LCD_2inch8.LCD_2inch8()
        self.disp.Init()
        self.disp.SPI.max_speed_hz = SPI_HZ
        self._cv = threading.Condition()
        self._pending = None            # bytes waiting to go out, or being sent
        self._failing = False
        self.send_s = self.wait_s = 0.0     # time spent sending, and time show() spent waiting
        self.sends = 0
        threading.Thread(target=self._sender, daemon=True, name="lcd-send").start()

    def splash(self, path):
        try:
            self.disp.ShowImage(Image.open(path))
        except Exception as e:
            log.warning("splash failed: %s", e)

    def show(self, frame565):
        data = frame565.tobytes()
        t0 = time.monotonic()
        with self._cv:
            while self._pending is not None:
                self._cv.wait()
            self._pending = data
            self.wait_s += time.monotonic() - t0
            self._cv.notify_all()

    def _sender(self):
        d = self.disp
        while True:
            with self._cv:
                while self._pending is None:
                    self._cv.wait()
                data = self._pending
            t0 = time.monotonic()
            try:
                d.command(0x36)
                d.data(0x00)  # portrait, same as the stock driver for 240x320 images
                d.SetWindows(0, 0, W, H)
                d.digital_write(d.DC_PIN, True)
                d.SPI.writebytes2(data)
                self._failing = False
            except Exception:
                if not self._failing:           # once, not 30 times a second
                    log.exception("sending a frame to the screen failed")
                self._failing = True
            self.send_s += time.monotonic() - t0
            self.sends += 1
            with self._cv:
                self._pending = None
                self._cv.notify_all()


class StockLeds:
    """Elecrow's 11 LED animations, 15 s each, in the order rgb_control.py cycles them."""

    SECONDS = 15.0
    METHODS = ("rainbow_gradient", "rainbow_flow_forward", "rainbow_flow_backward", "rainbow_trail",
               "rainbow_trail_forward_on", "rainbow_trail_backward_on", "green_base_forward",
               "green_base_backward", "color_run", "grb_fill", "breathing_rainbow")   # AnimationMode order

    def __init__(self, anim, color):
        self.anim, self.Color = anim, color
        self.mode, self.until = -1, 0.0

    def step(self, now):
        a = self.anim
        if now >= self.until:
            self.mode, self.until = (self.mode + 1) % len(self.METHODS), now + self.SECONDS
            # What LedAnimator.run_animation resets before each mode.
            a.flow_offset, a.color_index, a.frame_counter, a.hue_offset = 0.0, 0, 0, 0.0
            a.grb_color_index, a.grb_position = 0, 0
            a.breathing_brightness, a.breathing_direction, a.breathing_color_index = 1.0, -1, 0
            a._pixel_buffer = [self.Color(0, 0, 0)] * a.led_count
        getattr(a, self.METHODS[self.mode])()          # draws and shows on its own


class Leds:
    """The case's WS2812 LEDs on SPI1, opened through Elecrow's rgb_control.py."""

    def __init__(self):
        import rgb_control       # creating its LedAnimator also makes SIGTERM/SIGINT turn the LEDs off on exit
        self.anim = rgb_control.LedAnimator(led_count=LED_COUNT, spi_bus=1, spi_device=0)
        self.stock = StockLeds(self.anim, rgb_control.Color)
        self.cap = self.anim.brightness                 # Elecrow's 25 of 255
        self.last = None                                # what went out last, as GRB bytes
        backend = self.anim.strip._backend
        sent = backend.write

        def write(grb):                                 # both our frames and Elecrow's cycle pass through here
            self.last = grb
            sent(grb)
        backend.write = self._write = write

    def show(self, rgb):
        a = np.rint(np.clip(np.asarray(rgb, np.float32), 0, 1) * self.cap)
        self._write(a[:, (1, 0, 2)].astype(np.uint8))   # the strip wants GRB

    def shown(self):
        """The LEDs as they are, as 0-255 RGB levels before the brightness cap: 105 bytes."""
        try:
            grb = np.asarray(self.last, np.float32).reshape(-1, 3)[:LED_COUNT]
            if len(grb) == LED_COUNT:
                return np.clip(grb[:, (1, 0, 2)] * (255.0 / max(1, self.cap)), 0, 255).astype(np.uint8).tobytes()
        except (TypeError, ValueError):
            pass
        return bytes(LED_COUNT * 3)


class Mirror:
    """The screen and LEDs as they are, for pitower-stats to pass on to PiTower Monitor's case mirror.

    pitower-stats touches MIRROR_DIR/want about once a second while someone is watching. For 3 s after each
    touch, frames (at most 10 a second) go to MIRROR_DIR/frame: the RGB565 frame, then the LEDs as RGB.
    Nothing is written while nobody's watching, and /run is in memory, so the SSD never sees it."""

    EVERY = 0.1

    def __init__(self):
        self.until = self.last = 0.0
        self.ok, self.failing = self._setup(), False

    @staticmethod
    def _setup():
        try:
            os.makedirs(MIRROR_DIR, exist_ok=True)
            st = os.stat(os.path.dirname(STATE_FILE))           # the desktop user's, so pitower-stats can ask
            os.chown(MIRROR_DIR, st.st_uid, st.st_gid)
            os.chmod(MIRROR_DIR, 0o755)
            return True
        except OSError as e:
            log.warning("no case mirror for PiTower Monitor: %s", e)
            return False

    def check(self, now):
        if not self.ok:
            return
        try:
            age = time.time() - os.stat(os.path.join(MIRROR_DIR, "want")).st_mtime
        except OSError:
            age = 1e9
        self.until = now + 3.0 - age if age < 3.0 else 0.0

    def share(self, now, frame565, leds):
        if now >= self.until or now - self.last < self.EVERY:
            return
        self.last = now
        path = os.path.join(MIRROR_DIR, "frame")
        try:
            with open(path + ".tmp", "wb") as f:
                f.write(frame565.tobytes())
                f.write(leds.shown() if leds else bytes(LED_COUNT * 3))
            os.chmod(path + ".tmp", 0o644)
            os.replace(path + ".tmp", path)
            self.failing = False
        except Exception:
            if not self.failing:
                log.exception("sharing the screen with PiTower Monitor failed")
            self.failing = True


class Info:
    """The stock panel, refreshed every 2 s like the original."""

    period = 2.0

    def __init__(self):
        self.bg = stock.load_and_fit_image(os.path.join(STOCK_DIR, "Pictures", "bj-03.png"), (W, H))
        stock.init_network_speed()

    def frame(self, t):
        cpu, mem = stock.get_cpu_info(), stock.get_memory_info()
        disk, net = stock.get_disk_info("/"), stock.get_network_speed()
        img = self.bg.copy() if self.bg else Image.new("RGB", (W, H), "BLACK")
        stock.draw_text_overlay(ImageDraw.Draw(img), cpu, mem, disk, net)
        return to_565(img)


def _styles():
    from aurora import Aurora
    from christmas import Christmas
    from matrix import Matrix
    from swirl import Swirl
    styles = {"info": Info, "christmas": Christmas, "matrix": Matrix, "aurora": Aurora, "swirl": Swirl}
    try:
        from overclock_scene import Overclock      # needs python3-pygame; the other scenes don't
        styles["overclock"] = Overclock
    except Exception:
        log.exception("OVERCLOCK unavailable")
    try:
        from overclock3d_scene import Overclock3D
        styles["overclock3d"] = Overclock3D
    except Exception:
        log.exception("OVERCLOCK: THIRD DIMENSION unavailable")
    try:
        from cacheprizes_scene import CachePrizes
        styles["cacheprizes"] = CachePrizes
    except Exception:
        log.exception("OVERCLOCK: CACHE PRIZES unavailable")
    try:
        from rootaccess_scene import RootAccess
        styles["rootaccess"] = RootAccess
    except Exception:
        log.exception("ROOT ACCESS unavailable")
    try:
        from defragged_scene import Defragged
        styles["defragged"] = Defragged
    except Exception:
        log.exception("OVERCLOCK: DEFRAGGED unavailable")
    try:
        from frontsidebust_scene import FrontSideBust
        styles["frontsidebust"] = FrontSideBust
    except Exception:
        log.exception("OVERCLOCK: FRONT SIDE BUST unavailable")
    try:
        from launcher_scene import Launcher        # needs pygame and OVERCLOCK's font and pad code
        styles["launcher"] = Launcher
    except Exception:
        log.exception("the launcher is unavailable")
    return styles


STYLES = _styles()


def read_style():
    try:
        with open(STATE_FILE) as f:
            s = f.read().strip().lower()
        return s if s in STYLES else "info"
    except OSError:
        return "info"


def state_stamp():
    try:
        st = os.stat(STATE_FILE)
        return (st.st_ino, st.st_mtime_ns)
    except OSError:
        return None


def publish_styles():
    """Write the scene list for screen-style, if it changed."""
    text = "".join(s + "\n" for s in STYLES)
    try:
        with open(LIST_FILE) as f:
            if f.read() == text:
                return
    except OSError:
        pass
    try:
        with open(LIST_FILE + ".tmp", "w") as f:
            f.write(text)
        os.chmod(LIST_FILE + ".tmp", 0o644)
        os.replace(LIST_FILE + ".tmp", LIST_FILE)
    except OSError as e:
        log.warning("couldn't write %s: %s", LIST_FILE, e)


PREVIEW_SHOTS = {"info": (0,), "christmas": (0.5, 2.0), "matrix": (7.5,), "aurora": (2, 8, 16),
                 "swirl": (0, 3, 10, 20), "overclock": (1, 6), "overclock3d": (1, 6),
                 "cacheprizes": (1, 6), "rootaccess": (1, 6), "defragged": (1, 6), "frontsidebust": (1, 6),
                 "launcher": (0.5, 3)}
PREVIEW_LED_SECONDS = 12


def preview(outdir, names):
    """Simulate each scene on a fake clock: screen PNGs at a few moments, and an LED timeline
    (one row per LED frame, time running down, drawn with gamma so it reads like the real LEDs)."""
    os.makedirs(outdir, exist_ok=True)

    def save(arr565, name):
        v = arr565.astype(np.uint16)
        rgb = np.stack([(v >> 8) & 0xF8, (v >> 3) & 0xFC, (v << 3) & 0xF8], -1).astype(np.uint8)
        Image.fromarray(rgb).resize((W * 2, H * 2), Image.NEAREST).save(os.path.join(outdir, name))

    for name, cls in STYLES.items():
        if names and name not in names:
            continue
        view = cls()
        has_leds = hasattr(view, "leds")
        shots = sorted(PREVIEW_SHOTS.get(name, (0,)))
        end = max(shots[-1], PREVIEW_LED_SECONDS if has_leds else 0) + 1e-6   # summed periods drift a little
        t_frame = t_led = 0.0
        frame_s = led_s = 0.0
        frames, rows = 0, []
        while min(t_frame, t_led if has_leds else float("inf")) <= end:
            if not has_leds or t_frame <= t_led:
                t0 = time.perf_counter()
                f = view.frame(t_frame)
                frame_s, frames = frame_s + time.perf_counter() - t0, frames + 1
                while shots and t_frame >= shots[0] - 1e-9:
                    save(f, f"{name}-{shots.pop(0):04.1f}s.png")
                t_frame += view.period
            else:
                t0 = time.perf_counter()
                rows.append(np.clip(np.asarray(view.leds(t_led), np.float32), 0, 1))
                led_s += time.perf_counter() - t0
                t_led += LED_PERIOD
        msg = f"{name:10s} {frame_s / frames * 1000:6.2f} ms/frame"
        if rows:
            strip = np.stack(rows) ** (1 / 2.2) * 255
            img = np.repeat(np.repeat(strip, 2, axis=0), 8, axis=1)
            img[:, 7::8] = 0                                  # gaps between LEDs
            Image.fromarray(img.astype(np.uint8)).save(os.path.join(outdir, f"{name}-leds.png"))
            msg += f"   LEDs {led_s / len(rows) * 1000:5.2f} ms/frame"
        print(msg)


class PadWatcher(threading.Thread):
    """Start on any gamepad launches an OVERCLOCK game (the one played last), and Select opens the
    launcher, from whatever plain scene is showing. (While a game or the launcher is up, the pad is theirs.)

    Reads the kernel's input events for every device that also has a joystick (jsN) node. It
    doesn't grab them, so the game still sees the same presses once it's running."""

    EVENT = struct.Struct("llHHi")          # struct input_event on 64-bit Linux
    EV_KEY, BTN_SELECT, BTN_START = 0x01, 0x13A, 0x13B
    GAMES = ("overclock", "overclock3d", "cacheprizes", "rootaccess", "defragged", "frontsidebust")

    @property
    def GAME(self):
        try:
            from overclock_scene import last_game
            name = last_game()
        except Exception:
            name = "overclock"
        return name if name in STYLES else next((g for g in self.GAMES if g in STYLES), "overclock")

    def __init__(self):
        super().__init__(daemon=True, name="pad-watcher")
        self.files = {}

    @staticmethod
    def _pads():
        found = set()
        try:
            with open("/proc/bus/input/devices") as f:
                for line in f:
                    if line.startswith("H: Handlers="):
                        names = line.split("=", 1)[1].split()
                        if any(n.startswith("js") for n in names):
                            found.update("/dev/input/" + n for n in names if n.startswith("event"))
        except OSError:
            pass
        return found

    def _rescan(self):
        pads = self._pads()
        for path in list(self.files):
            if path not in pads:
                self.files.pop(path).close()
        for path in pads - set(self.files):
            try:
                self.files[path] = open(path, "rb", buffering=0)
                log.info("gamepad on %s: Start launches %s%s", path, self.GAME,
                         ", Select opens the launcher" if "launcher" in STYLES else "")
            except OSError as e:
                log.warning("can't read gamepad %s: %s", path, e)

    def _pressed(self, f):
        """The buttons pressed down in what's waiting to be read."""
        data = f.read(self.EVENT.size * 64)
        down = set()
        for i in range(0, len(data) - self.EVENT.size + 1, self.EVENT.size):
            _, _, etype, code, value = self.EVENT.unpack_from(data, i)
            if etype == self.EV_KEY and value == 1:
                down.add(code)
        return down

    def run(self):
        next_scan = 0.0
        while True:
            if time.monotonic() >= next_scan:
                self._rescan()
                next_scan = time.monotonic() + 2.0
            if not self.files:
                time.sleep(2.0)
                continue
            try:
                ready, _, _ = select.select(list(self.files.values()), [], [], 2.0)
            except (OSError, ValueError):
                next_scan = 0.0
                continue
            for f in ready:
                try:
                    down = self._pressed(f)
                except OSError:               # unplugged
                    next_scan = 0.0
                    continue
                if self.BTN_START in down:
                    want = self.GAME
                elif self.BTN_SELECT in down:
                    want = "launcher"
                else:
                    continue
                playing = getattr(STYLES.get(read_style()), "is_game", False)   # a game (or the launcher) is up
                if not playing and want in STYLES:
                    try:
                        write_style(want)
                    except OSError as e:
                        log.warning("couldn't switch to %s: %s", want, e)


def retire(view):
    """Let a scene that's being replaced tidy up (OVERCLOCK stops its sound)."""
    close = getattr(view, "close", None)
    if close:
        try:
            close()
        except Exception:
            log.exception("closing a scene failed")


def make_scene(name, previous, scr=None, current=None):
    """A new scene object, or None if it won't start. Scenes that offer a way out (OVERCLOCK's
    EXIT GAME) are told which scene to go back to; swapping from one game to the other keeps the
    scene from before the first game. The launcher also hears what it was opened over (current),
    which its Back returns to."""
    try:
        view = STYLES[name]()
    except Exception:
        log.exception("%s failed to start", name)
        return None
    if hasattr(view, "previous") and previous:
        view.previous = previous
    if hasattr(view, "opened_from"):
        view.opened_from = current
    if hasattr(view, "screen"):        # scenes that report the screen link's timing
        view.screen = scr
    return view


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        return preview(sys.argv[2], sys.argv[3:])

    scr = Screen()
    scr.splash(os.path.join(STOCK_DIR, "LCD_Module_RPI_code", "RaspberryPi", "python", "pic", "LCD_2inch8.png"))
    # Same handshake the stock script sends to the case controller after starting the LCD.
    stock.bus.write_i2c_block_data(CASE_MCU, 0x00, [0xFF, 0xFF])
    time.sleep(0.1)
    stock.bus.write_i2c_block_data(CASE_MCU, 0x00, [0xFF, 0xF9])
    time.sleep(0.1)
    try:
        leds = Leds()
    except Exception:
        log.exception("case LEDs unavailable; running the screen only")
        leds = None
    publish_styles()
    if any(g in STYLES for g in PadWatcher.GAMES + ("launcher",)):
        PadWatcher().start()
    mirror = Mirror()

    start = time.monotonic()
    style, stamp = read_style(), state_stamp()
    view = make_scene(style, None, scr)
    if view is None:
        style, view = "info", Info()
    scene_leds = True
    log.info("style: %s", style)
    next_frame = next_led = next_check = time.monotonic()
    while True:
        now = time.monotonic()
        t = now - start
        if now >= next_check:
            next_check = now + 0.5
            mirror.check(now)
            s = state_stamp()
            if s != stamp:
                stamp, new = s, read_style()
                if new != style:
                    retire(view)                     # before the new scene starts: they may share the sound device
                    back = getattr(view, "previous", None) if getattr(view, "is_game", False) else style
                    fresh = make_scene(new, back, scr, style)
                    if fresh is None:
                        new, fresh = "info", Info()
                    style, view, scene_leds = new, fresh, True
                    next_frame = now
                    log.info("style: %s", style)
        if leds and now >= next_led:
            next_led = max(next_led + LED_PERIOD, now)
            if scene_leds and hasattr(view, "leds"):
                try:
                    leds.show(view.leds(t))
                except Exception:
                    log.exception("%s LEDs failed; stock LED cycle instead", style)
                    scene_leds = False
            else:
                try:
                    leds.stock.step(now)
                except Exception:
                    log.exception("stock LED cycle failed; LEDs left as they are")
                    leds = None
        if now >= next_frame:
            try:
                f = view.frame(t)
                scr.show(f)
                mirror.share(now, f, leds)
            except Exception:
                if style == "info":
                    raise
                log.exception("%s failed; falling back to info", style)
                retire(view)
                style, view = "info", Info()
            next_frame = max(next_frame + view.period, now)
        wake = min(next_frame, next_check, next_led if leds else next_frame)
        time.sleep(max(0.0, wake - time.monotonic()))


if __name__ == "__main__":
    main()
