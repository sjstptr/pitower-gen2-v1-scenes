"""Input for one or two players: every pad (and the keyboard) read on its own.

Gamepads go through SDL's game controller layer when SDL knows the pad, so every pad gets one layout:
  d-pad / left stick   left and right move, down drops faster, up drops all the way
  A / cross   turn clockwise (and menu OK)        B / circle   turn anticlockwise (and menu back)
  X / square, L1, R1   SWAP the fragment          Y / triangle   OVERCLOCK
  L2 / R2   CHKDSK          Start   pause         Select   back
Pads SDL doesn't know fall back to raw buttons, which OPTIONS > CONTROLLER SET UP can assign.

Keyboard: arrows or WASD move (up or Space drops all the way), X turns clockwise and Z anticlockwise,
C or Shift swaps, F overclocks, E runs CHKDSK, Enter or P pauses, Esc goes back.

poll() gives one Snapshot a tick: the menu view (every device merged, with key repeat) plus one
PSnap per device in .devs, so in VERSUS each player reads their own pad.
"""
import pygame

try:
    from pygame._sdl2 import controller as sdlc
except Exception:          # very old pygame
    sdlc = None

K = pygame
KEYMAP = {
    "left": (K.K_LEFT, K.K_a), "right": (K.K_RIGHT, K.K_d), "up": (K.K_UP, K.K_w), "down": (K.K_DOWN, K.K_s),
    "hard": (K.K_SPACE,), "rcw": (K.K_x, K.K_k), "rccw": (K.K_z, K.K_j), "swap": (K.K_c, K.K_LSHIFT, K.K_RSHIFT, K.K_l),
    "oc": (K.K_f, K.K_o), "chk": (K.K_e, K.K_v, K.K_i), "start": (K.K_RETURN, K.K_p),
    "back": (K.K_ESCAPE, K.K_BACKSPACE), "ok": (K.K_RETURN, K.K_SPACE, K.K_x, K.K_k),
}
# raw-button fallback, Xbox-style numbering
DEFAULT_RAW = {"rcw": [0], "rccw": [1], "swap": [2, 4, 5], "oc": [3], "chk": [6, 7], "back": [8], "start": [9]}
REMAP_ORDER = ["rcw", "rccw", "swap", "oc", "chk", "start"]
STICK = 0.55               # a stick pushed this far counts as a direction
STICK_UP = 0.8             # ...and this far up for a hard drop, so a sloppy push doesn't drop by accident


class PSnap:
    """One device this tick: what's held, and what was pressed."""
    __slots__ = ("dev", "held", "left", "right", "down", "hard", "rcw", "rccw", "swap", "oc", "chk", "start",
                 "back", "confirm", "active")

    def __init__(self, dev=None):
        self.dev = dev
        self.held = set()
        self.left = self.right = self.down = False
        self.hard = self.rcw = self.rccw = self.swap = self.oc = self.chk = False
        self.start = self.back = self.confirm = self.active = False


class Snapshot:
    """The merged view for menus, plus each device's PSnap. (mx, my are always 0: the stick counts as a
    direction here, but the Pi scene's idle check reads them, as it does for the shooters.)"""
    __slots__ = ("up", "down", "left", "right", "confirm", "back", "start", "select", "any", "held", "devs",
                 "mx", "my")

    def __init__(self):
        self.up = self.down = self.left = self.right = False
        self.confirm = self.back = self.start = self.select = self.any = False
        self.held = set()
        self.devs = {}
        self.mx = self.my = 0.0


def merge(snaps):
    """Every device as one player (1P games)."""
    out = PSnap("all")
    for s in snaps:
        out.held |= s.held
        for k in ("left", "right", "down", "hard", "rcw", "rccw", "swap", "oc", "chk", "start", "back", "confirm",
                  "active"):
            if getattr(s, k):
                setattr(out, k, True)
    if out.left and out.right:
        out.left = out.right = False
    return out


class Pad:
    def __init__(self, index):
        self.ctrl = None
        if sdlc is not None:
            try:
                if sdlc.is_controller(index):
                    self.ctrl = sdlc.Controller(index)
            except Exception:
                self.ctrl = None
        if self.ctrl is not None:
            self.joy = self.ctrl.as_joystick()
        else:
            self.joy = pygame.joystick.Joystick(index)
            self.joy.init()
        self.iid = self.joy.get_instance_id()
        self.name = self.ctrl.name if self.ctrl is not None else self.joy.get_name()
        n = (self.joy.get_name() or "").lower()
        # PlayStation pads on Linux's own driver also report L2/R2 as plain buttons; some adapters only do that.
        self.sony_raw = "playstation" in n and self.joy.get_numbuttons() >= 13

    def read(self, custom):
        held = set()
        c, j = self.ctrl, self.joy
        sx = sy = 0.0
        if c is not None and not custom:
            b = c.get_button
            for btn, act in ((pygame.CONTROLLER_BUTTON_A, "rcw"), (pygame.CONTROLLER_BUTTON_B, "rccw"),
                             (pygame.CONTROLLER_BUTTON_X, "swap"), (pygame.CONTROLLER_BUTTON_LEFTSHOULDER, "swap"),
                             (pygame.CONTROLLER_BUTTON_RIGHTSHOULDER, "swap"), (pygame.CONTROLLER_BUTTON_Y, "oc"),
                             (pygame.CONTROLLER_BUTTON_START, "start"), (pygame.CONTROLLER_BUTTON_BACK, "back"),
                             (pygame.CONTROLLER_BUTTON_DPAD_UP, "up"), (pygame.CONTROLLER_BUTTON_DPAD_DOWN, "down"),
                             (pygame.CONTROLLER_BUTTON_DPAD_LEFT, "left"),
                             (pygame.CONTROLLER_BUTTON_DPAD_RIGHT, "right")):
                if b(btn):
                    held.add(act)
            ax = c.get_axis
            if ax(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > 12000 or ax(pygame.CONTROLLER_AXIS_TRIGGERLEFT) > 12000:
                held.add("chk")
            if self.sony_raw:
                nb = j.get_numbuttons()
                if (nb > 7 and j.get_button(7)) or (nb > 6 and j.get_button(6)):
                    held.add("chk")
            sx, sy = ax(pygame.CONTROLLER_AXIS_LEFTX) / 32767, ax(pygame.CONTROLLER_AXIS_LEFTY) / 32767
        else:
            m = custom or DEFAULT_RAW
            nb = j.get_numbuttons()
            for act, buttons in m.items():
                if any(isinstance(x, int) and x < nb and j.get_button(x) for x in buttons):
                    held.add(act)
            if j.get_numhats():
                hx, hy = j.get_hat(0)
                if hx < 0:
                    held.add("left")
                if hx > 0:
                    held.add("right")
                if hy > 0:
                    held.add("up")
                if hy < 0:
                    held.add("down")
            if j.get_numaxes() >= 2:
                sx, sy = j.get_axis(0), j.get_axis(1)
        # the stick: whichever way it's pushed most
        if abs(sx) > abs(sy):
            if sx < -STICK:
                held.add("left")
            elif sx > STICK:
                held.add("right")
        elif sy > STICK:
            held.add("down")
        elif sy < -STICK_UP:
            held.add("up")
        if "rcw" in held:
            held.add("ok")
        return held


class Controls:
    REPEAT_DELAY, REPEAT_EVERY = 16, 5

    def __init__(self, pad_map=None, keyboard=True):
        pygame.joystick.init()
        if sdlc is not None:
            try:
                sdlc.init()
            except Exception:
                pass
        self.keyboard = keyboard
        self.custom = {k: list(v) for k, v in pad_map.items()} if pad_map else None
        self.pads = {}
        self.prev = set()
        self.dev_prev = {}
        self.hold_ticks = {}
        self.raw_buttons = []
        self.override = None       # demo / tests: a function returning {dev: PSnap}
        for i in range(pygame.joystick.get_count()):
            self._open(i)

    def _open(self, index):
        try:
            p = Pad(index)
        except pygame.error:
            return
        if "motion sensors" in (p.name or "").lower():
            return
        self.pads[p.iid] = p

    @property
    def pad_name(self):
        for p in self.pads.values():
            return p.name
        return None

    @property
    def joys(self):
        return self.pads

    def handle(self, ev):
        if ev.type == pygame.JOYDEVICEADDED:
            if not any(p.joy.get_instance_id() == getattr(ev, "instance_id", -1) for p in self.pads.values()):
                self._open(ev.device_index)
        elif ev.type == pygame.JOYDEVICEREMOVED:
            self.pads.pop(ev.instance_id, None)
            self.dev_prev.pop(ev.instance_id, None)
        elif ev.type == pygame.JOYBUTTONDOWN:
            self.raw_buttons.append(ev.button)

    def _keyboard(self):
        held = set()
        try:
            keys = pygame.key.get_pressed()
        except pygame.error:
            return held
        for act, codes in KEYMAP.items():
            if any(keys[c] for c in codes):
                held.add(act)
        return held

    def _snap(self, dev, held):
        s = PSnap(dev)
        s.held = held
        prev = self.dev_prev.get(dev, set())
        new = held - prev
        self.dev_prev[dev] = set(held)
        s.left = "left" in held and "right" not in held
        s.right = "right" in held and "left" not in held
        s.down = "down" in held
        s.hard = bool(new & {"up", "hard"})
        s.rcw = "rcw" in new
        s.rccw = "rccw" in new
        s.swap = "swap" in new
        s.oc = "oc" in new
        s.chk = "chk" in new
        s.start = "start" in new
        s.back = "back" in new
        s.confirm = bool(new & {"ok", "start"})
        s.active = bool(new)
        return s

    def poll(self):
        out = Snapshot()
        if self.override is not None:
            devs = self.override()
        else:
            devs = {}
            if self.keyboard:
                devs["kb"] = self._snap("kb", self._keyboard())
            for p in list(self.pads.values()):
                try:
                    held = p.read(self.custom)
                except pygame.error:
                    held = set()
                devs[p.iid] = self._snap(p.iid, held)
        out.devs = devs
        held = set()
        for s in devs.values():
            held |= s.held
        new = held - self.prev
        out.held = held
        out.any = bool(new)
        out.confirm = bool(new & {"ok", "start"})
        out.back = bool(new & {"back", "rccw"})
        out.start = "start" in new
        out.select = "back" in new
        for d in ("up", "down", "left", "right"):
            if d in held:
                n = self.hold_ticks.get(d, 0) + 1
                self.hold_ticks[d] = n
                rep = n == 1 or (n > self.REPEAT_DELAY and (n - self.REPEAT_DELAY) % self.REPEAT_EVERY == 0)
                setattr(out, d, rep)
            else:
                self.hold_ticks[d] = 0
        self.prev = held
        return out

    def take_raw(self):
        b, self.raw_buttons = self.raw_buttons, []
        return b
