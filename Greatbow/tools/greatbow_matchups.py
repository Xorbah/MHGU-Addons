"""Matchup-specific inputs for the isolated Guild Greatbow test hunter.

Motion pairs and timing estimates are scoped to the listed Village quests.
No monster, projectile or player state is written by this controller.
"""
from math import hypot

from greatbow_field_tactics import pivot
from greatbow_punish import DOWN, READY, Punish


class Matchup(Punish):
    def __init__(self, quest, *, close_range=True):
        super().__init__(quest)
        self.flat_reach = 295 if close_range else 490

    def observe(self, now, motion, mx, mz, present=True):
        super().observe(now, motion, mx, mz, present)
        if self.motion is None:
            return
        # Do not spend a fresh opening just because R is available. Only
        # accept these named approach / roar cues once per observed episode.
        if (self.quest, motion) in {(807, (2, 9)), (807, (1, 0)), (1020, (2, 12))}:
            self.source = (motion, self.since)

    def opening(self, now):
        if not self.source or self.source[1] == self.used:
            return None
        cue, start = self.source
        age = now - start
        if cue in DOWN.get(self.quest, ()):
            # Wait for the bounce before taking a bearing on a fallen Maccao.
            if self.quest == 206 and age < 1.35:
                return None
            return super().opening(now)
        if self.quest == 807:
            if cue == (2, 9):
                return "approach" if self.motion == cue and .15 <= age <= 1.85 else None
            if cue == (1, 0):
                return "roar" if self.motion == cue and .12 <= age <= 1.3 else None
            if cue in ((7, 0), (7, 4)):
                return None
        if self.quest == 1020 and cue == (2, 12):
            return "turn" if self.motion == cue and .2 <= age <= 1.1 else None
        opening = super().opening(now)
        if self.quest == 1002:
            # Avoid planting into the burrow. Wait for Diablos to turn.
            return opening if opening == "after attack" and self.motion == (2, 3) else None
        if self.quest == 1006 and opening == "follow-through":
            # Rajang's rush and long windup chained before the arrow left.
            if cue in ((7, 1), (7, 55)):
                return None
        if self.quest == 1020:
            # Commit early during recoveries. Waiting for neutral cost all
            # four plants in the previous Valstrax end-only trial.
            if opening == "after attack" or cue == (7, 16):
                return None
        if self.quest == 910 and cue == (7, 14) and opening == "follow-through":
            return None
        return opening

    def choose(self, now, action, distance, drawn, stamina, stick, height, hp):
        if drawn and action in READY and self.motion is not None:
            if self.quest == 206 and self.motion == (10, 175):
                age = now - self.since
                if self.used == self.since or age > 5.3:
                    return .08, ()
                # The arrow leaves at a fixed height. Close on flat ground
                # to intersect the low body before the shaft climbs. On an
                # uphill shot a confirmed rise already supplies clearance.
                reach = 1320 if height <= -65 else self.flat_reach
                if distance > reach and age < 4.95:
                    return .13, (stick + " 9",)
                if age < 1.35 or distance > reach + 130 or height > 45:
                    return .06, ()
            if self.opening(now) and self.quest in (1002, 1006):
                limit = 1080 if self.quest == 1002 else 1100
                if distance > limit:
                    return .11, (stick + " 8",)
        return super().choose(now, action, distance, drawn, stamina, stick, height, hp)

    def aim(self, dx, dz, yaw, tick):
        """Use the normal planted pivot. Never lead a topple or a stationary body."""
        if (self.motion is None or self.motion in DOWN.get(self.quest, ())
                or self.quest == 206 or tick < 92 or len(self.history) < 2):
            return pivot(dx, dz, yaw)
        t, x, z = self.history[0]
        now, mx, mz = self.history[-1]
        dt = now - t
        if dt < .12 or now - self.since < dt:
            return pivot(dx, dz, yaw)
        vx, vz = (mx-x)/dt, (mz-z)/dt
        speed = hypot(vx, vz)
        if not 80 <= speed <= 1450:
            return pivot(dx, dz, yaw)
        # Estimate short flight time from field contacts. Bound the offset
        # when the target abruptly changes direction or moves close.
        distance = hypot(dx, dz)
        lead = min(distance / 4250, 145 / speed, .16 * distance / speed)
        return pivot(dx + vx*lead, dz + vz*lead, yaw)
