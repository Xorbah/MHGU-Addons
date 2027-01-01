"""Gamepad-only 90-tick trial for Rathian, Glavenus and Rajang."""
from greatbow_cue import CueHunter
from greatbow_evade108 import approach
from greatbow_strafe90 import StrafeHunter
from greatbow_target import TargetHunter


class FieldStrafe:
    # Use the same calibrated R renewals, without Diablos-specific openings,
    # bone IDs, or charge recognition.
    hold = StrafeHunter.hold

    def __init__(self, quest):
        super().__init__(quest)
        self.renewals = []
        self.strafes = []
        self.last_strafe = 0
        self.side = 0
        self.next_strafe = 0.

    def observe(self, now, motion, mx, mz, present=True):
        if not present or not self.history or now-self.history[-1][0] > .45:
            self.side = 0
        super().observe(now, motion, mx, mz, present)

    def lateral_input(self, now, phase, tick, shot, action, dx, dz):
        if (phase != 4 or action not in ((16, 0), (16, 1)) or not self.motion
                or not shot or not 1 <= tick <= 14):
            self.side = 0
            return ()
        if shot != self.last_strafe:
            self.last_strafe = shot
            self.next_strafe = now
            _, across = approach(self.history, dx, dz)
            self.side = 1 if shot % 2 else -1
            if abs(across) > 180:
                self.side = -1 if across > 0 else 1
        if not self.side or now < self.next_strafe:
            return ()
        self.next_strafe = now+.09
        cmd = "STICK_LEFT 9" if self.side == 1 else "STICK_RIGHT 9"
        self.strafes.append([round(now, 3), shot, tick, self.side, cmd])
        return (cmd,)


class FieldCue(FieldStrafe, CueHunter):
    pass


class FieldTarget(FieldStrafe, TargetHunter):
    pass


def field_hunter(quest):
    if quest == 1006:
        return FieldTarget(quest)
    if quest in (807, 910):
        return FieldCue(quest)
    raise ValueError("Unsupported field strafe quest")
