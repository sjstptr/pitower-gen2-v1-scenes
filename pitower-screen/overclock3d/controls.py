"""Twin-stick input: keyboard and gamepads merged into one snapshot per tick.

Gamepads go through SDL's game controller layer when SDL knows the pad (Xbox, PlayStation, Switch and
most others, including PlayStation adapters on the Pi), so every pad gets the same layout:
  left stick / d-pad   fly up, down, left, right       right stick   forward and back
  R1 / RB   fire        R2 / RT   bomb        L1 / LB   next weapon        L2 / LT   barrel roll
  Y / triangle   overclock        A / cross   fire too, and menu OK        B / circle   menu back
  Start   pause         Back / Select   back
Pads SDL doesn't know fall back to raw buttons, which OPTIONS > CONTROLLER SET UP can assign.
"""
import pygame

try:
    from pygame._sdl2 import controller as sdlc
except Exception:          # very old pygame
    sdlc = None

ACTIONS = ("fire", "bomb", "cycle", "roll", "oc", "start", "back")
KEY = pygame
KEYMAP = {
    "left": (KEY.K_LEFT, KEY.K_a), "right": (KEY.K_RIGHT, KEY.K_d), "up": (KEY.K_UP, KEY.K_w),
    "down": (KEY.K_DOWN, KEY.K_s), "fwd": (KEY.K_r, KEY.K_PAGEUP), "aft": (KEY.K_f, KEY.K_PAGEDOWN),
    "fire": (KEY.K_j, KEY.K_SPACE, KEY.K_z), "bomb": (KEY.K_k, KEY.K_x), "cycle": (KEY.K_l, KEY.K_TAB, KEY.K_c),
    "roll": (KEY.K_LSHIFT, KEY.K_RSHIFT, KEY.K_i), "oc": (KEY.K_o, KEY.K_v), "start": (KEY.K_RETURN, KEY.K_p),
    "back": (KEY.K_ESCAPE, KEY.K_BACKSPACE),
}
# raw-button fallback, Xbox-style numbering
DEFAULT_RAW = {"fire": [5, 0], "bomb": [7], "cycle": [4], "roll": [6], "oc": [3], "start": [9], "back": [8]}
DEAD = 0.2


def _stick(x, y):
    """Radial dead zone, rescaled so the edge of the dead zone is zero."""
    m = (x * x + y * y) ** 0.5
    if m < DEAD:
        return 0.0, 0.0
    k = min(1.0, (m - DEAD) / (1 - DEAD)) / m
    return x * k, y * k


class Snapshot:
    __slots__ = ("mx", "my", "mz", "fire", "fire_held", "bomb", "cycle", "roll", "oc", "start", "back",
                 "confirm", "up", "down", "left", "right", "held", "any")

    def __init__(self):
        self.mx = self.my = self.mz = 0.0      # left stick (my: up is +), right stick forward is +
        self.fire = self.fire_held = False
        self.bomb = self.cycle = self.roll = self.oc = self.start = self.back = self.confirm = False
        self.up = self.down = self.left = self.right = False
        self.held = set()
        self.any = False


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

    def read(self, held, custom):
        c, j = self.ctrl, self.joy
        mx = my = mz = 0.0
        if c is not None and not custom:
            ax = c.get_axis
            mx, my = _stick(ax(pygame.CONTROLLER_AXIS_LEFTX) / 32767, ax(pygame.CONTROLLER_AXIS_LEFTY) / 32767)
            _, mz = _stick(ax(pygame.CONTROLLER_AXIS_RIGHTX) / 32767, ax(pygame.CONTROLLER_AXIS_RIGHTY) / 32767)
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
            if ax(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > 12000:
                held.add("bomb")
            if ax(pygame.CONTROLLER_AXIS_TRIGGERLEFT) > 12000:
                held.add("roll")
            if self.sony_raw:
                nb = j.get_numbuttons()
                if nb > 7 and j.get_button(7):
                    held.add("bomb")
                if nb > 6 and j.get_button(6):
                    held.add("roll")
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
            if na >= 4:
                ry = j.get_axis(3) if na >= 5 and abs(j.get_axis(4)) < 0.05 else j.get_axis(4) if na >= 5 else j.get_axis(3)
                _, mz = _stick(0.0, ry)
        return mx, -my, -mz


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
        self.hold_ticks = {}
        self.raw_buttons = []
        self.override = None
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
        elif ev.type == pygame.JOYBUTTONDOWN:
            self.raw_buttons.append(ev.button)

    def _held(self):
        held = set()
        mx = my = mz = 0.0
        if self.keyboard:
            try:
                keys = pygame.key.get_pressed()
                for act, codes in KEYMAP.items():
                    if any(keys[c] for c in codes):
                        held.add(act)
            except pygame.error:
                pass
        for p in list(self.pads.values()):
            try:
                x, y, z = p.read(held, self.custom)
            except pygame.error:
                continue
            if abs(x) + abs(y) > abs(mx) + abs(my):
                mx, my = x, y
            if abs(z) > abs(mz):
                mz = z
        dx = ("right" in held) - ("left" in held)
        dy = ("up" in held) - ("down" in held)
        if dx or dy:
            mx, my = float(dx), float(dy)
            if dx and dy:
                mx, my = mx * 0.7071, my * 0.7071
        dz = ("fwd" in held) - ("aft" in held)
        if dz:
            mz = float(dz)
        return held, max(-1.0, min(1.0, mx)), max(-1.0, min(1.0, my)), max(-1.0, min(1.0, mz))

    def poll(self):
        s = Snapshot()
        if self.override is not None:
            held, s.mx, s.my, s.mz = self.override()
        else:
            held, s.mx, s.my, s.mz = self._held()
            # sticks count as directions for menus
            if s.mx < -0.6: held.add("left")
            if s.mx > 0.6: held.add("right")
            if s.my > 0.6: held.add("up")
            if s.my < -0.6: held.add("down")
        new = held - self.prev
        s.held = held
        s.any = bool(new - {"left", "right", "up", "down"}) or bool(new)
        s.fire_held = "fire" in held
        s.fire = s.fire_held
        s.bomb = "bomb" in new
        s.cycle = "cycle" in new
        s.roll = "roll" in new
        s.oc = "oc" in new
        s.start = "start" in new
        s.back = "back" in new
        s.confirm = bool(new & {"ok", "start"}) or ("fire" in new and "ok" not in held)
        for d in ("up", "down", "left", "right"):
            if d in held:
                n = self.hold_ticks.get(d, 0) + 1
                self.hold_ticks[d] = n
                rep = n == 1 or (n > self.REPEAT_DELAY and (n - self.REPEAT_DELAY) % self.REPEAT_EVERY == 0)
                setattr(s, d, rep)
            else:
                self.hold_ticks[d] = 0
        self.prev = held
        return s

    def take_raw(self):
        b, self.raw_buttons = self.raw_buttons, []
        return b
