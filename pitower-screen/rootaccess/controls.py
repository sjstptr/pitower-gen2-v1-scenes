"""Input for ROOT ACCESS: every button means something, so it gets its own layout.

  left stick / d-pad   move (menus: move the cursor)
  right stick          aim (otherwise skills aim at the nearest enemy you're facing)
  R1  PHOTON (hold)    R2  TRACE (hold)     L1  NOVA          L2  BLINK
  Triangle / Y  SUPERNOVA     Square / X  COOLANT (heal)     Cross / A  use, pick up, menu OK
  Circle / B    menu back     Start  pause                    Select / Back  inventory

Keyboard and mouse (PC): WASD move, the mouse aims, left button PHOTON, right button TRACE, Q NOVA,
Space BLINK, F SUPERNOVA, R COOLANT, E use, I or Tab inventory, Enter or P pause, Esc back. The
arrow keys aim and fire PHOTON too.

poll() merges every device into one Snapshot: `held` (action names held now), `pressed` (new this
tick), sticks, and up/down/left/right with key repeat for menus.
"""
import math

import pygame

try:
    from pygame._sdl2 import controller as sdlc
except Exception:
    sdlc = None

K = pygame
KEYMAP = {
    "left": (K.K_a,), "right": (K.K_d,), "up": (K.K_w,), "down": (K.K_s,),
    "aleft": (K.K_LEFT,), "aright": (K.K_RIGHT,), "aup": (K.K_UP,), "adown": (K.K_DOWN,),
    "nova": (K.K_q, K.K_1), "trace": (K.K_2,), "blink": (K.K_SPACE, K.K_LSHIFT, K.K_RSHIFT),
    "super": (K.K_f, K.K_3), "potion": (K.K_r, K.K_4), "act": (K.K_e, K.K_x, K.K_j),
    "start": (K.K_RETURN, K.K_p), "back": (K.K_ESCAPE, K.K_BACKSPACE), "select": (K.K_i, K.K_TAB),
    "l1": (K.K_q,),
}
# menus: which held actions count as OK
OK = ("act",)
# pads SDL doesn't know: common PlayStation-style DirectInput numbering
DEFAULT_RAW = {"super": [0], "back": [1], "act": [2], "potion": [3], "blink": [4], "trace": [5], "nova": [6],
               "fire": [7], "select": [8], "start": [9], "l1": [6], "r1": [7]}
DEAD = 0.22
AIM_DEAD = 0.35


def _stick(x, y, dead=DEAD):
    m = math.hypot(x, y)
    if m < dead:
        return 0.0, 0.0
    k = min(1.0, (m - dead) / (1 - dead)) / m
    return x * k, y * k


class Snapshot:
    __slots__ = ("held", "pressed", "mx", "my", "ax", "ay", "tx", "ty", "up", "down", "left", "right", "any",
                 "mouse")

    def __init__(self):
        self.held, self.pressed = set(), set()
        self.mx = self.my = self.ax = self.ay = 0.0
        self.tx = self.ty = None            # PC mouse: aim at this screen point
        self.up = self.down = self.left = self.right = False
        self.any = False
        self.mouse = False

    def hit(self, action):
        return action in self.pressed

    def aiming(self):
        return self.ax * self.ax + self.ay * self.ay > 0.04 or self.tx is not None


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
        # PlayStation pads on Linux's own driver also report L2/R2 as plain buttons; some adapters only do that
        self.sony_raw = "playstation" in n and self.joy.get_numbuttons() >= 13

    def read(self):
        held = set()
        c, j = self.ctrl, self.joy
        mx = my = ax = ay = 0.0
        if c is not None:
            ax_ = c.get_axis
            mx, my = _stick(ax_(pygame.CONTROLLER_AXIS_LEFTX) / 32767, ax_(pygame.CONTROLLER_AXIS_LEFTY) / 32767)
            ax, ay = _stick(ax_(pygame.CONTROLLER_AXIS_RIGHTX) / 32767, ax_(pygame.CONTROLLER_AXIS_RIGHTY) / 32767,
                            AIM_DEAD)
            b = c.get_button
            for btn, act in ((pygame.CONTROLLER_BUTTON_RIGHTSHOULDER, "fire"),
                             (pygame.CONTROLLER_BUTTON_LEFTSHOULDER, "nova"),
                             (pygame.CONTROLLER_BUTTON_RIGHTSHOULDER, "r1"),
                             (pygame.CONTROLLER_BUTTON_LEFTSHOULDER, "l1"),
                             (pygame.CONTROLLER_BUTTON_Y, "super"), (pygame.CONTROLLER_BUTTON_X, "potion"),
                             (pygame.CONTROLLER_BUTTON_A, "act"), (pygame.CONTROLLER_BUTTON_B, "back"),
                             (pygame.CONTROLLER_BUTTON_START, "start"), (pygame.CONTROLLER_BUTTON_BACK, "select"),
                             (pygame.CONTROLLER_BUTTON_DPAD_UP, "up"), (pygame.CONTROLLER_BUTTON_DPAD_DOWN, "down"),
                             (pygame.CONTROLLER_BUTTON_DPAD_LEFT, "left"),
                             (pygame.CONTROLLER_BUTTON_DPAD_RIGHT, "right")):
                if b(btn):
                    held.add(act)
            if ax_(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > 12000:
                held.add("trace")
            if ax_(pygame.CONTROLLER_AXIS_TRIGGERLEFT) > 12000:
                held.add("blink")
            if self.sony_raw:
                nb = j.get_numbuttons()
                if nb > 7 and j.get_button(7):
                    held.add("trace")
                if nb > 6 and j.get_button(6):
                    held.add("blink")
        else:
            nb = j.get_numbuttons()
            for act, buttons in DEFAULT_RAW.items():
                if any(x < nb and j.get_button(x) for x in buttons):
                    held.add(act)
            if j.get_numhats():
                hx, hy = j.get_hat(0)
                if hx < 0: held.add("left")
                if hx > 0: held.add("right")
                if hy > 0: held.add("up")
                if hy < 0: held.add("down")
            na = j.get_numaxes()
            if na >= 2:
                mx, my = _stick(j.get_axis(0), j.get_axis(1))
            if na >= 6:
                ax, ay = _stick(j.get_axis(3), j.get_axis(4), AIM_DEAD)
            elif na >= 4:
                ax, ay = _stick(j.get_axis(2), j.get_axis(3), AIM_DEAD)
        return held, (mx, my), (ax, ay)


class Controls:
    REPEAT_DELAY, REPEAT_EVERY = 14, 4

    def __init__(self, keyboard=True):
        pygame.joystick.init()
        if sdlc is not None:
            try:
                sdlc.init()
            except Exception:
                pass
        self.keyboard = keyboard
        self.pads = {}
        self.prev = set()
        self.hold_ticks = {}
        self.override = None           # tests: a function returning a Snapshot
        self.mouse_map = None          # PC: window pixel -> game pixel, or None
        self.mouse_seen = -999
        self.mouse_pos = None
        self.ticks = 0
        self.menu_arrows = set()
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

    def handle(self, ev):
        if ev.type == pygame.JOYDEVICEADDED:
            if not any(p.joy.get_instance_id() == getattr(ev, "instance_id", -1) for p in self.pads.values()):
                self._open(ev.device_index)
        elif ev.type == pygame.JOYDEVICEREMOVED:
            self.pads.pop(ev.instance_id, None)
        elif ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            self.mouse_seen = self.ticks

    def poll(self):
        self.ticks += 1
        if self.override is not None:
            return self.override()
        out = Snapshot()
        held = set()
        best = 0.0
        for p in list(self.pads.values()):
            try:
                h, (mx, my), (ax, ay) = p.read()
            except pygame.error:
                continue
            held |= h
            if abs(mx) + abs(my) > best:
                best = abs(mx) + abs(my)
                out.mx, out.my = mx, my
            if ax * ax + ay * ay > out.ax * out.ax + out.ay * out.ay:
                out.ax, out.ay = ax, ay
        if self.keyboard:
            self._keyboard(out, held)
        dx = ("right" in held) - ("left" in held)
        dy = ("down" in held) - ("up" in held)
        if (dx or dy) and abs(out.mx) + abs(out.my) < 0.1:
            k = 0.7071 if dx and dy else 1.0
            out.mx, out.my = dx * k, dy * k
        # sticks count as directions in menus
        if out.mx < -0.6: held.add("left")
        if out.mx > 0.6: held.add("right")
        if out.my < -0.6: held.add("up")
        if out.my > 0.6: held.add("down")
        new = held - self.prev
        self.prev = held
        out.held, out.pressed = held, new
        out.any = bool(new) or abs(out.mx) + abs(out.my) > 0.3 or out.aiming()
        menu = set(held)
        if self.menu_arrows:
            menu |= self.menu_arrows
        for d in ("up", "down", "left", "right"):
            if d in menu:
                n = self.hold_ticks.get(d, 0) + 1
                self.hold_ticks[d] = n
                setattr(out, d, n == 1 or (n > self.REPEAT_DELAY and (n - self.REPEAT_DELAY) % self.REPEAT_EVERY == 0))
            else:
                self.hold_ticks[d] = 0
        return out

    def _keyboard(self, out, held):
        try:
            keys = pygame.key.get_pressed()
        except pygame.error:
            return
        kb = set()
        for act, codes in KEYMAP.items():
            if any(keys[c] for c in codes):
                kb.add(act)
        ax = ("aright" in kb) - ("aleft" in kb)
        ay = ("adown" in kb) - ("aup" in kb)
        self.menu_arrows = {d for d, k in (("left", "aleft"), ("right", "aright"), ("up", "aup"), ("down", "adown"))
                            if k in kb}
        if ax or ay:
            k = 0.7071 if ax and ay else 1.0
            out.ax, out.ay = ax * k, ay * k
            kb.add("fire")
        held |= {a for a in kb if a not in ("aleft", "aright", "aup", "adown")}
        self.mouse_pos = None
        if self.mouse_map is not None and self.ticks - self.mouse_seen < 240:
            try:
                pos = self.mouse_map(pygame.mouse.get_pos())
                b = pygame.mouse.get_pressed()
            except pygame.error:
                pos, b = None, (0, 0, 0)
            self.mouse_pos = pos
            if pos is not None:
                out.tx, out.ty = pos
                out.mouse = True
                if b[0]:
                    held.add("fire")
                if b[2]:
                    held.add("trace")
