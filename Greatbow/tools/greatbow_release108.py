"""Time ordinary Guild releases against the 108-tick Diablos trial."""
from greatbow_escape import EscapeHunter


def ticks_left(phase, marker):
    if phase == 1:
        return 108 - marker
    if phase != 2:
        raise ValueError("Expected plant or pull")
    # The 84-tick pull displays 120 animation markers. Each seven ticks
    # visits offsets 0, 2, 4, 6, 7, 8, 9 in the next group of ten.
    groups, offset = divmod(marker, 10)
    return 84 - 7 * groups - (offset // 2 if offset < 6 else offset - 3)


def hold_frames(left):
    # Overlapping button presses expire independently in rendered frames.
    # Retire long holds early and let the final short pulse cross readiness.
    return min(14, left + 3) if left >= 2 else 0


class ReleaseHunter(EscapeHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.renewals = []

    def hold(self, now, phase, tick, draw, alive=True):
        # Keep CueHunter's arming and cancellation rules. Only play() can arm
        # a new ordinary shot. Never continue an Art or reacquire a lost draw.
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
            self.active_draw = None
            return ()
        left = ticks_left(phase, tick)
        frames = hold_frames(left)
        gap = .115 if left > 21 else .065 if left > 8 else .025
        if not frames or now - self.last_input < gap:
            return ()
        self.last_input = now
        self.renewals.append([round(now, 3), draw, phase, tick, left, frames])
        return (f"R {frames}",)
