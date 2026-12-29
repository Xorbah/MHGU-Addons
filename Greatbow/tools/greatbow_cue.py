"""Maintain one R hold with short overlapping gamepad inputs, based on draw progress."""
from greatbow_precision import PRECISION, PrecisionHunter

START = "R 72 10"


class CueHunter(PrecisionHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.armed_at = None
        self.active_draw = None
        self.last_input = -10.

    def play(self, *args, **kwargs):
        wait, commands = super().play(*args, **kwargs)
        if commands and commands[-1] == PRECISION:
            self.armed_at = args[0] if args else kwargs["now"]
            commands = (*commands[:-1], START)
        return wait, commands

    def hold(self, now, phase, tick, draw, alive=True):
        # Never extend an Art, another plant, a reaction, or a ready/finished shot.
        if not alive or phase in (3, 4):
            self.active_draw = self.armed_at = None
        if phase not in (1, 2) or not alive:
            self.active_draw = None
            return ()
        if self.armed_at is not None:
            if 0 <= now - self.armed_at <= 1.2 and phase == 1:
                self.active_draw = draw
                self.last_input = now
            self.armed_at = None
        if not draw or draw != self.active_draw:
            return ()
        # A 60 fps input lasts two frames per draw tick at full speed. The game
        # advances faster per frame under load. Renew shorter holds near full draw.
        left = 120 - tick if phase == 2 else 144 - tick
        if left <= 2:
            return ()
        gap = .20 if left > 28 else .075 if left > 12 else .025
        if now - self.last_input < gap:
            return ()
        self.last_input = now
        return (f"R {min(30, left + 4)}",)
