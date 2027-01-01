"""Guild Diablos input trial for the 90-tick draw and post-launch strafe."""
from greatbow_diablos import RUSHES
from greatbow_evade108 import EvadeHunter, approach
from greatbow_release108 import hold_frames


def ticks_left(phase, marker):
    if phase == 1:
        return 90-marker
    if phase != 2:
        raise ValueError("Expected plant or pull")
    # 0, 2, ..., 18, 19 in each group of twenty animation markers.
    group, offset = divmod(marker, 20)
    return 66-11*group-(offset+1)//2


class StrafeHunter(EvadeHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.strafes = []
        self.strafe = None

    def hold(self, now, phase, tick, draw, alive=True):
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

    def observe(self, now, motion, mx, mz, present=True):
        if not present or not self.history or now-self.history[-1][0] > .45:
            self.strafe = None
        super().observe(now, motion, mx, mz, present)

    def after_shot(self, now, phase, tick, shots, action, distance, stamina, dx, dz):
        if phase in (1, 2, 3):
            self.strafe = None
        if (phase != 4 or not shots or shots == self.recoil or not 1 <= tick <= 14
                or action not in ((16, 0), (16, 1)) or not self.motion):
            return super().after_shot(now, phase, tick, shots, action, distance, stamina, dx, dz)
        # Keep the original recovery budget. Choose the side opposite the
        # projected crossing or head, alternating only if neither resolves it.
        self.side = 1 if shots % 2 else -1
        head = self.points.get(103)
        if head:
            offset = (head[0]-self.origin[0])*dz - (head[2]-self.origin[2])*dx
            if abs(offset) > 40*distance:
                self.side = -1 if offset > 0 else 1
        _, across = approach(self.history, dx, dz)
        if abs(across) > 180:
            self.side = -1 if across > 0 else 1
        self.exit_until = now + 2.35
        self.recoil = shots
        self.escape = None
        self.watch = (shots, now) if self.motion in RUSHES else None
        self.stepped = False
        self.attempts = 0
        self.next_input = now
        self.strafe = shots, self.side
        return ()

    def evade(self, now, phase, tick, shots, action, stamina, view, dx, dz):
        if self.strafe:
            number, side = self.strafe
            if phase == 4 and shots == number and tick < 18 and action in ((16, 0), (16, 1)):
                if tick > 14 or now < self.next_input:
                    return None
                self.next_input = now+.09
                cmd = "STICK_LEFT 9" if side == 1 else "STICK_RIGHT 9"
                self.strafes.append([round(now, 3), shots, tick, side, cmd])
                return .09, (cmd,)
            self.strafe = None
        return super().evade(now, phase, tick, shots, action, stamina, view, dx, dz)
