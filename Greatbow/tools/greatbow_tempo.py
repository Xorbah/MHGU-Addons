"""Optional Diablos Guild controller for spacing and earlier commitments."""
from math import hypot

from greatbow_cue import START
from greatbow_diablos import RECOVERIES, RUSHES
from greatbow_exit import offset_stick
from greatbow_punish import READY
from greatbow_range import RangeHunter

# Keep the original minimum age for the double swing and burrow precursor.
# Only relax the most predictable stops, and only after a fresh speed check.
SETTLE = {4: 2.20, 15: 1.25, 3: 2.60, 72: 2.55, 5: 2.30, 21: 1.95}
TURNS = {(2, 3), (2, 2), (1, 3)}
NEAR, FAR = 750, 1750


class TempoHunter(RangeHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.turn = None
        self.last_commit = -100.
        self.spacing = []

    def observe(self, now, motion, mx, mz, present=True):
        if not present or not self.history or now-self.history[-1][0] > .45:
            self.turn = None
        super().observe(now, motion, mx, mz, present)

    def settled(self, now):
        if self.below or not self.motion or self.danger(now) or not self.history:
            return False
        start, x, z = self.history[0]
        end, u, v = self.history[-1]
        return (start >= self.since and .14 <= end-start <= .35 and
                0 <= now-end <= .10 and hypot(x-u, z-v) <= 210*(end-start))

    def window(self, now):
        original = super().window(now)
        if not self.recovery or self.spent == self.recovery or not self.settled(now):
            return original
        motion, start = self.recovery
        if motion != self.motion:
            return original
        early, late, near, far = RECOVERIES[motion[1]]
        if SETTLE.get(motion[1], early) <= now-start <= late:
            # Allow an already clear shot before spending the opening walking.
            return max(650, near-100) if near > 750 else near, min(2050, far+300)
        return original

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        ready = (action in READY and self.motion and drawn and slot == 0 and
                 hp >= 35 and stamina >= 380 and abs(height) <= 145 and
                 now >= self.cooldown and now >= self.exit_until and not self.below)
        if ready:
            bounds = self.window(now)
            if bounds and bounds[0] <= distance <= bounds[1]:
                # Preserve the regular recovery input, Arts and targeting. Skip
                # the optional lateral step once the hunter can already fire.
                self.adjusted = self.recovery
            elif (self.motion in TURNS and self.turn != self.since and hp >= 70
                  and 950 <= distance <= 1850 and abs(height) <= 110
                  and .32 <= now-self.since <= 1.55 and self.settled(now)
                  and now-self.last_commit >= 7 and not self.recovery):
                self.turn = self.since
                self.armed_at = self.last_commit = now
                self.cooldown = now+.95
                self.events.append([round(now, 3), "turn input", self.motion, round(distance)])
                return .72, (stick+" 13", START)
            elif (self.motion[0] != 6 and not self.danger(now) and
                  (self.motion not in RUSHES or self.stationary(now))):
                if distance > FAR:
                    self.spacing.append([round(now, 3), "approach", round(distance)])
                    return (.21, (stick+" 16",)) if distance > 2300 else (.12, (stick+" 9",))
                if distance < NEAR and not bounds:
                    self.spacing.append([round(now, 3), "back out", round(distance)])
                    return .16, (offset_stick(stick, self.side*3)+" 11",)
                if (1100 <= distance <= 1520 and self.motion in TURNS and
                        now-self.since < .32 and hp >= 70):
                    return .07, ()
        wait, commands = super().play(now, action, distance, drawn, stamina, stick,
                                      height, hp, slot, counters)
        if commands and commands[-1] == START:
            self.last_commit = now
        return wait, commands
