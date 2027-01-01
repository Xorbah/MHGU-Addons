"""Optional Guild field test. Give an incoming Diablos charge a lateral exit."""
from greatbow_diablos import RUSHES
from greatbow_exit import offset_stick
from greatbow_field_tactics import steer
from greatbow_punish import READY
from greatbow_tempo import TempoHunter


class EscapeHunter(TempoHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.escape = None

    def observe(self, now, motion, mx, mz, present=True):
        if not present or not self.history or now-self.history[-1][0] > .45:
            self.escape = None
        super().observe(now, motion, mx, mz, present)

    def incoming(self, dx, dz, distance):
        if self.motion not in RUSHES or not 650 <= distance <= 2250:
            return False
        if len(self.history) >= 2:
            t, x, z = self.history[0]
            end, mx, mz = self.history[-1]
            if end > t and (mx-x)*dx + (mz-z)*dz > 300*distance*(end-t):
                return False  # already passing us
        head = self.points.get(103)
        if head:
            hx, hz = head[0]-self.origin[0], head[2]-self.origin[2]
            if hx*dx + hz*dz > 80*distance:
                return False
            lateral = hx*dz - hz*dx
            if abs(lateral) > 25*distance:
                self.side = -1 if lateral > 0 else 1
        return True

    def after_shot(self, now, phase, tick, shots, action, distance, stamina, dx, dz):
        if phase in (1, 2, 3):
            self.escape = None
        if (phase == 4 and shots and shots != self.recoil and 1 <= tick <= 14
                and action in ((16, 0), (16, 1)) and stamina >= 150
                and self.incoming(dx, dz, distance)):
            # Save stamina for a sideways roll. Early B forces a backward step.
            self.recoil = shots
            self.exit_until = now + 2.35
            self.escape = shots, now, dx, dz
            self.attempts = 0
            self.next_input = now
            self.events.append([round(now, 3), "escape plan", shots, tick, self.side])
            return ()
        return super().after_shot(now, phase, tick, shots, action, distance, stamina, dx, dz)

    def evade(self, now, phase, tick, shots, action, stamina, view):
        if not self.escape:
            return None
        shot, start, dx, dz = self.escape
        if (shot != shots or phase not in (0, 4) or now-start > 1.45
                or action[0] >= 64 or self.motion not in RUSHES
                or action in ((1, 6), (1, 56))):
            self.escape = None
            return None
        if now < self.next_input:
            return None
        # Hold the original world-space escape line even as the camera swings.
        direction = offset_stick(steer(dx, dz, view)[0], self.side*2)
        if phase == 4 and tick < 18:
            if tick >= 14:
                self.next_input = now + .12
                return .12, (direction+" 12",)
            return None
        if action not in READY and (phase != 4 or self.attempts):
            return None
        if stamina < 150 or self.attempts >= 2:
            self.escape = None
            return None
        self.attempts += 1
        self.dodged = shot
        self.last_roll = self.last_side = now
        self.next_input = now + .32
        self.events.append([round(now, 3), "escape roll", shot, tick, direction])
        return .40, (direction+" 18", "B 7 1")
