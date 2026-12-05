"""Twin-stick input for one or two players: every pad (and the keyboard and mouse) read on its own.

Gamepads go through SDL's game controller layer when SDL knows the pad (Xbox, PlayStation, Switch and
most others, including PlayStation adapters on the Pi), so every pad gets the same layout:
  left stick / d-pad   move              right stick   aim and fire, any direction
  R1 / RB   fire the way you're facing     R2 / RT   bomb        L1 / LB   next weapon
  L2 / LT   dash        Y or X / triangle or square   overclock        A / cross   fire too, and menu OK
  B / circle   menu back        Start   pause, and joins a second player
Pads SDL doesn't know fall back to raw buttons, which OPTIONS > CONTROLLER SET UP can assign.

Keyboard: WASD move, arrow keys aim and fire, Space or Shift dash, Q next weapon, E bomb, F overclock.
On a PC the mouse aims too: hold the left button to fire at the pointer, right button to dash,
wheel to change weapon.

poll() gives one Snapshot a tick: the menu view (every device merged, with key repeat) plus one
PSnap per device in .devs, so each player reads their own pad.
"""
import math

import pygame

try:
    from pygame._sdl2 import controller as sdlc
except Exception:          # very old pygame
    sdlc = None

ACTIONS = ("fire", "bomb", "cycle", "dash", "oc", "start", "back")
K = pygame
KEYMAP = {
    "left": (K.K_a,), "right": (K.K_d,), "up": (K.K_w,), "down": (K.K_s,),
    "aleft": (K.K_LEFT,), "aright": (K.K_RIGHT,), "aup": (K.K_UP,), "adown": (K.K_DOWN,),
    "fire": (K.K_j, K.K_z), "bomb": (K.K_e, K.K_x, K.K_k), "cycle": (K.K_q, K.K_TAB, K.K_c, K.K_l),
    "dash": (K.K_SPACE, K.K_LSHIFT, K.K_RSHIFT, K.K_i), "oc": (K.K_f, K.K_v, K.K_o),
    "start": (K.K_RETURN, K.K_p), "back": (K.K_ESCAPE, K.K_BACKSPACE),
    "ok": (K.K_RETURN, K.K_SPACE, K.K_z, K.K_j),
}
# raw-button fallback, Xbox-style numbering
DEFAULT_RAW = {"fire": [5, 0], "bomb": [7], "cycle": [4], "dash": [6], "oc": [3], "start": [9], "back": [8]}
DEAD = 0.22
AIM_DEAD = 0.4             # the right stick fires once it's pushed this far


def _stick(x, y, dead=DEAD):
    """Radial dead zone, rescaled so the edge of the dead zone is zero."""
    m = math.hypot(x, y)
    if m < dead:
        return 0.0, 0.0
    k = min(1.0, (m - dead) / (1 - dead)) / m
    return x * k, y * k


class PSnap:
    """One device's input this tick, in screen directions (x right, y down)."""
    __slots__ = ("dev", "mx", "my", "ax", "ay", "fire", "tx", "ty", "bomb", "cycle", "dash", "oc", "start",
                 "back", "confirm", "held", "active")

    def __init__(self, dev=None):
        self.dev = dev
        self.mx = self.my = self.ax = self.ay = 0.0
        self.fire = False          # fire the way you're facing (R1, or the right stick when it's pushed)
        self.tx = self.ty = None   # mouse: fire at this point
        self.bomb = self.cycle = self.dash = self.oc = self.start = self.back = False
        self.confirm = False       # OK / Start / fire pressed this tick (menus: who's 1P)
        self.held = set()
        self.active = False        # touched anything this tick

    def aiming(self):
        return self.ax * self.ax + self.ay * self.ay > 0.04 or self.tx is not None


class Snapshot:
    """The merged view for menus, plus each device's PSnap."""
    __slots__ = ("fire", "bomb", "cycle", "dash", "oc", "start", "back", "confirm", "up", "down", "left", "right",
                 "held", "any", "devs", "mx", "my")

    def __init__(self):
        self.fire = self.bomb = self.cycle = self.dash = self.oc = self.start = self.back = self.confirm = False
        self.up = self.down = self.left = self.right = False
        self.held = set()
        self.any = False
        self.devs = {}
        self.mx = self.my = 0.0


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
        """-> (held, (mx, my), (ax, ay)) with y pointing down."""
        held = set()
        c, j = self.ctrl, self.joy
        mx = my = ax = ay = 0.0
        if c is not None and not custom:
            ax_ = c.get_axis
            mx, my = _stick(ax_(pygame.CONTROLLER_AXIS_LEFTX) / 32767, ax_(pygame.CONTROLLER_AXIS_LEFTY) / 32767)
            ax, ay = _stick(ax_(pygame.CONTROLLER_AXIS_RIGHTX) / 32767, ax_(pygame.CONTROLLER_AXIS_RIGHTY) / 32767,
                            AIM_DEAD)
            b = c.get_button
            if b(pygame.CONTROLLER_BUTTON_RIGHTSHOULDER) or b(pygame.CONTROLLER_BUTTON_A):
                held.add("fire")
            if b(pygame.CONTROLLER_BUTTON_A):
                held.add("ok")
            if b(pygame.CONTROLLER_BUTTON_LEFTSHOULDER):
                held.add("cycle")
            if b(pygame.CONTROLLER_BUTTON_Y) or b(pygame.CONTROLLER_BUTTON_X):
                held.add("oc")
            if b(pygame.CONTROLLER_BUTTON_START):
                held.add("start")
            if b(pygame.CONTROLLER_BUTTON_BACK) or b(pygame.CONTROLLER_BUTTON_B):
                held.add("back")
            if ax_(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > 12000:
                held.add("bomb")
            if ax_(pygame.CONTROLLER_AXIS_TRIGGERLEFT) > 12000:
                held.add("dash")
            if self.sony_raw:
                nb = j.get_numbuttons()
                if nb > 7 and j.get_button(7):
                    held.add("bomb")
                if nb > 6 and j.get_button(6):
                    held.add("dash")
            for btn, d in ((pygame.CONTROLLER_BUTTON_DPAD_UP, "up"), (pygame.CONTROLLER_BUTTON_DPAD_DOWN, "down"),
                           (pygame.CONTROLLER_BUTTON_DPAD_LEFT, "left"),
                           (pygame.CONTROLLER_BUTTON_DPAD_RIGHT, "right")):
                if b(btn):
                    held.add(d)
        else:
            m = custom or DEFAULT_RAW
            nb = j.get_numbuttons()
            for act, buttons in m.items():
                if any(isinstance(x, int) and x < nb and j.get_button(x) for x in buttons):
                    held.add(act)
            if "fire" in held:
                held.add("ok")
            if j.get_numhats():
                hx, hy = j.get_hat(0)
                if hx < 0: held.add("left")
                if hx > 0: held.add("right")
                if hy > 0: held.add("up")
                if hy < 0: held.add("down")
            na = j.get_numaxes()
            if na >= 2:
                mx, my = _stick(j.get_axis(0), j.get_axis(1))
            # right stick: axes 3 and 4 on Linux PlayStation-style pads (2 and 5 are the triggers),
            # 2 and 3 on most other generic pads
            if na >= 6:
                ax, ay = _stick(j.get_axis(3), j.get_axis(4), AIM_DEAD)
            elif na >= 4:
                ax, ay = _stick(j.get_axis(2), j.get_axis(3), AIM_DEAD)
        return held, (mx, my), (ax, ay)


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
        self.mouse_map = None      # PC: window pixel -> game pixel, or None
        self.mouse_seen = -999
        self.mouse_pos = None
        self.wheel = 0
        self.mouse_buttons = set()
        self.ticks = 0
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

    def devices(self):
        return (["kb"] if self.keyboard else []) + list(self.pads)

    def handle(self, ev):
        if ev.type == pygame.JOYDEVICEADDED:
            if not any(p.joy.get_instance_id() == getattr(ev, "instance_id", -1) for p in self.pads.values()):
                self._open(ev.device_index)
        elif ev.type == pygame.JOYDEVICEREMOVED:
            self.pads.pop(ev.instance_id, None)
        elif ev.type == pygame.JOYBUTTONDOWN:
            self.raw_buttons.append(ev.button)
        elif ev.type == pygame.MOUSEMOTION:
            self.mouse_seen = self.ticks
        elif ev.type == pygame.MOUSEWHEEL:
            self.wheel += 1
            self.mouse_seen = self.ticks
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            self.mouse_seen = self.ticks

    def _keyboard(self):
        s = PSnap("kb")
        try:
            keys = pygame.key.get_pressed()
        except pygame.error:
            return s
        held = s.held
        for act, codes in KEYMAP.items():
            if any(keys[c] for c in codes):
                held.add(act)
        dx = ("right" in held) - ("left" in held)
        dy = ("down" in held) - ("up" in held)
        if dx and dy:
            s.mx, s.my = dx * 0.7071, dy * 0.7071
        else:
            s.mx, s.my = float(dx), float(dy)
        ax = ("aright" in held) - ("aleft" in held)
        ay = ("adown" in held) - ("aup" in held)
        if ax or ay:
            k = 0.7071 if ax and ay else 1.0
            s.ax, s.ay = ax * k, ay * k
        self.mouse_pos = None
        if self.mouse_map is not None and self.ticks - self.mouse_seen < 180:
            try:
                pos = self.mouse_map(pygame.mouse.get_pos())
                b = pygame.mouse.get_pressed()
            except pygame.error:
                pos, b = None, (0, 0, 0)
            self.mouse_pos = pos
            if pos is not None:
                if b[0]:
                    s.tx, s.ty = pos
                    held.add("mfire")
                if b[2]:
                    held.add("dash")
        if self.wheel:
            held.add("cycle")
            self.wheel = 0
        return s

    def _pad(self, p):
        s = PSnap(p.iid)
        try:
            held, (s.mx, s.my), (s.ax, s.ay) = p.read(self.custom)
        except pygame.error:
            return s
        s.held = held
        dx = ("right" in held) - ("left" in held)
        dy = ("down" in held) - ("up" in held)
        if dx or dy:
            k = 0.7071 if dx and dy else 1.0
            s.mx, s.my = dx * k, dy * k
        return s

    def _edges(self, s):
        prev = self.dev_prev.get(s.dev, set())
        new = s.held - prev
        self.dev_prev[s.dev] = set(s.held)
        s.fire = "fire" in s.held
        s.bomb = "bomb" in new
        s.cycle = "cycle" in new
        s.dash = "dash" in new
        s.oc = "oc" in new
        s.start = "start" in new
        s.back = "back" in new
        s.confirm = bool(new & {"ok", "start", "fire"})
        s.active = bool(new) or abs(s.mx) + abs(s.my) > 0.3 or s.aiming()

    def poll(self):
        self.ticks += 1
        out = Snapshot()
        if self.override is not None:
            devs = self.override()
        else:
            devs = {}
            if self.keyboard:
                devs["kb"] = self._keyboard()
            for p in list(self.pads.values()):
                devs[p.iid] = self._pad(p)
            for s in devs.values():
                self._edges(s)
        out.devs = devs
        held = set()
        mx = my = 0.0
        for s in devs.values():
            held |= s.held
            if abs(s.mx) + abs(s.my) > abs(mx) + abs(my):
                mx, my = s.mx, s.my
        out.mx, out.my = mx, my
        # sticks and the aim keys count as directions for menus
        if mx < -0.6: held.add("left")
        if mx > 0.6: held.add("right")
        if my < -0.6: held.add("up")
        if my > 0.6: held.add("down")
        for a, d in (("aleft", "left"), ("aright", "right"), ("aup", "up"), ("adown", "down")):
            if a in held:
                held.add(d)
        new = held - self.prev
        out.held = held
        out.any = bool(new)
        out.fire = "fire" in held
        out.bomb = "bomb" in new
        out.cycle = "cycle" in new
        out.dash = "dash" in new
        out.oc = "oc" in new
        out.start = "start" in new
        out.back = "back" in new
        out.confirm = bool(new & {"ok", "start"}) or ("fire" in new and "ok" not in held)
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
