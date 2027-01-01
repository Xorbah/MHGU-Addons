"""Optional Guild Diablos trial. Choose a post-launch exit from observed closure."""
from math import hypot

from greatbow_diablos import RUSHES
from greatbow_exit import offset_stick
from greatbow_field_tactics import steer
from greatbow_punish import READY
from greatbow_release108 import ReleaseHunter


def approach(history, dx, dz):
    """Inward speed and signed transverse speed, relative to the hunter."""
    distance = hypot(dx, dz)
    if len(history) < 2 or not distance:
        return 0., 0.
    t, x, z = history[0]
    end, mx, mz = history[-1]
    if not .04 <= end-t <= .4:
        return 0., 0.
    scale = distance*(end-t)
    return (-((mx-x)*dx + (mz-z)*dz)/scale, ((mx-x)*dz - (mz-z)*dx)/scale)


class EvadeHunter(ReleaseHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.watch = None
        self.defenses = []

    def observe(self, now, motion, mx, mz, present=True):
        if not present or not self.history or now-self.history[-1][0] > .45:
            self.watch = None
        super().observe(now, motion, mx, mz, present)

    def after_shot(self, now, phase, tick, shots, action, distance, stamina, dx, dz):
        if phase in (1, 2, 3):
            self.watch = None
        if (phase != 4 or not shots or shots == self.recoil or not 1 <= tick <= 14
                or action not in ((16, 0), (16, 1)) or self.motion not in RUSHES
                or distance > 2400):
            return super().after_shot(now, phase, tick, shots, action, distance, stamina, dx, dz)

        self.recoil = shots
        self.exit_until = now + 2.35
        self.escape = None
        self.watch = shots, now
        self.attempts = 0
        self.next_input = now
        self.stepped = False
        self.incoming(dx, dz, distance)  # pick the side away from the head, if visible
        return ()

    def evade(self, now, phase, tick, shots, action, stamina, view, dx, dz):
        if not self.watch:
            return super().evade(now, phase, tick, shots, action, stamina, view)
        shot, start = self.watch
        if (shot != shots or phase not in (0, 4) or now-start > 1.9 or action[0] >= 64
                or self.motion not in RUSHES or action == (1, 6)):
            self.watch = None
            return None
        if now < self.next_input or action == (1, 56):
            return None
        gap = hypot(dx, dz)
        closing, across = approach(self.history, dx, dz)
        if closing < -900 or gap > 2650:
            self.watch = None
            return None
        if abs(across) > 180 and not self.attempts:
            self.side = -1 if across > 0 else 1
        direction = offset_stick(steer(dx, dz, view)[0], self.side*2)
        # B before recovery tick 18 commits to a backward Recoil Step.
        # Spend it only if a charge threatens contact before a roll can start.
        if phase == 4 and tick < 18:
            if self.stepped or action not in ((16, 0), (16, 1)):
                return None
            if (stamina >= 150 and (gap <= 670 or
                    (closing > 650 and gap-650 <= closing*((18-tick)/30+.06)))):
                self.stepped = True
                self.events.append([round(now, 3), "step input", shot, tick, self.motion])
                kind, wait, commands = "step", .12, ("B 5",)
            elif tick >= 14:
                kind, wait, commands = "align", .075, (direction+" 7",)
            else:
                return None
        elif action in READY or (phase == 4 and action in ((16, 0), (16, 1))):
            # Keep moving across a tracking windup. Roll as the gap closes,
            # avoiding an early roll that ends just as the horns arrive.
            if (stamina >= 150 and self.attempts < 2 and
                    (gap <= 820 or (closing > 450 and gap-650 <= .26*closing))):
                self.attempts += 1
                self.dodged = shot
                self.last_roll = self.last_side = now
                self.events.append([round(now, 3), "exit roll", shot, direction])
                kind, wait, commands = "roll", .30, (direction+" 16", "B 7 1")
            else:
                self.events.append([round(now, 3), "flank", shot, direction])
                kind, wait, commands = "flank", .09, (direction+" 8",)
        else:
            return None
        self.next_input = now+wait
        self.defenses.append([round(now, 3), shot, phase, tick, kind, round(gap),
                              round(closing), round(stamina, 1), list(commands)])
        return wait, commands
