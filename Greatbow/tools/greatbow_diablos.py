"""Post-attack positioning for the isolated Guild hunter in Village quest 1002."""
from math import hypot

from greatbow_cue import CueHunter, START
from greatbow_prepared import lateral
from greatbow_punish import READY

# Earliest observed late attack phase, latest useful start and horizontal range.
# Time alone is insufficient. Require a settled target and an unspent attack.
RECOVERIES = {
    4: (2.55, 5.70, 560, 1740),
    15: (1.45, 3.60, 590, 1850),
    2: (3.45, 4.75, 850, 1470),  # second swing can still hit near 3 s
    5: (2.65, 4.55, 860, 1450),
    8: (2.90, 4.55, 780, 1450),
    21: (2.30, 3.35, 800, 1450),
    3: (3.10, 4.85, 900, 1650),
    72: (3.00, 4.40, 960, 1620),
}
RUSHES = {(7, n) for n in (3, 4, 15, 16, 71, 72)}


class DiablosHunter(CueHunter):
    def __init__(self, quest):
        if quest != 1002:
            raise ValueError("Diablos timings are specific to Village 1002")
        super().__init__(quest)
        self.recovery = None
        self.spent = None

    def observe(self, now, motion, mx, mz, present=True):
        previous = self.motion
        gap = not self.history or now - self.history[-1][0] > .45
        super().observe(now, motion, mx, mz, present)
        if not present or gap:
            # Joining mid-attack does not establish when the attack began.
            self.recovery = None
        elif motion != previous:
            if motion[0] == 7 and motion[1] in RECOVERIES:
                self.recovery = (motion, now)
            elif not (motion == (2, 3) and self.recovery and previous == self.recovery[0]):
                self.recovery = None

    def window(self, now):
        if not self.recovery or self.recovery == self.spent or self.below or not self.history:
            return None
        motion, start = self.recovery
        early, late, near, far = RECOVERIES[motion[1]]
        if not early <= now - start <= late:
            return None
        if self.motion != motion and (self.motion != (2, 3) or now - self.since > .55):
            return None
        t, x, z = self.history[0]
        end, mx, mz = self.history[-1]
        if (not .14 <= end - t <= .35 or not 0 <= now - end <= .10 or
                hypot(mx - x, mz - z) > 245 * (end - t)):
            return None
        return near, far

    def opening(self, now):
        # Suppress the inherited stationary-turn fallback and its low-HP override.
        return None

    def prioritize(self, now, action, drawn, distance, height, hp, stamina, slot, healer):
        # Retain the earlier preference for healing outside a clear opportunity.
        bounds = self.window(now)
        return bool(bounds and self.recovery[0][1] in (4, 15) and 55 <= hp < 85 and
                    drawn and action in READY and slot == 0 and stamina >= 400 and
                    healer.pending is None and now >= healer.grace and abs(height) <= 125
                    and bounds[0] <= distance <= bounds[1] and now >= self.cooldown)

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        if not hp or action not in READY or not self.motion:
            return .08, ()
        if self.below or self.motion in ((2, 7), (2, 8)) or self.motion[0] == 6:
            # The surfacing motion begins a few frames below ground. Keep its
            # timestamp, but never fire until the target is visible and settled.
            if self.motion != (7, 15):
                self.recovery = None
            return .14, (lateral(stick) + " 10",)
        bounds = self.window(now)
        if (bounds and drawn and slot == 0 and hp >= 35 and stamina >= 380
                and abs(height) <= 145 and now >= self.cooldown):
            near, far = bounds
            if distance > far:
                return .12, (stick + " 8",)
            if distance >= near:
                self.spent = self.recovery
                key = self.art_key(now, distance) if distance <= 1170 else None
                if key:
                    self.last_art = now
                    self.events.append([round(now, 2), "art input", key])
                    return .87, (stick + " 12", key + " 8 17")
                self.armed_at = now
                self.cooldown = now + .95
                motion, start = self.recovery
                self.events.append([round(now, 3), "recovery input", motion,
                                    round(now - start, 3), round(distance), hp])
                return .72, (stick + " 13", START)
        if self.motion in RUSHES and (now - self.since < 1.95 or not self.stationary(now)):
            # Step into range as the surfacing attack settles, instead of rolling
            # sideways again after it has already passed.
            if self.motion == (7, 15) and now - self.since >= 1.2 and distance > 1500:
                return .12, (stick + " 8",)
            return super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
        self.end_rush = -100.
        if not drawn or (slot != 0 and self.coat_tries < 4):
            # Handle setup directly so an expired rush cannot start an uncoated draw.
            if not drawn:
                return .58, ("X 7",)
            if now - self.last_load < 2:
                return .12, ()
            self.coat_tries += 1
            self.last_load = now
            return 1.2, ("X 9 1", "A 9 1")
        if (self.motion == (0, 1) and slot == 0 and hp >= 35 and stamina >= 380
                and 550 <= distance <= 1640 and abs(height) <= 145 and self.stationary(now)
                and now - self.since < 4.8 and self.used != self.since and now >= self.cooldown):
            self.used = self.since
            self.armed_at = now
            self.events.append([round(now, 3), "idle input", round(distance)])
            return .72, (stick + " 13", START)
        if self.motion == (2, 4) and slot == 0:
            # Preserve the quest's initial approach opportunity.
            return super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
        # At the tail of a double swing or rush, move out of point-blank
        # range while we can still walk. Recheck motion and range next poll.
        if (self.recovery and self.recovery != self.spent and self.motion == self.recovery[0]
                and not self.danger(now) and stamina >= 380):
            early, late, near, _ = RECOVERIES[self.motion[1]]
            if early - .85 <= now - self.since <= late and distance < near:
                return .14, (lateral(lateral(stick)) + " 9",)
        return self.choose(now, action, distance, drawn, stamina, stick, height, hp)
