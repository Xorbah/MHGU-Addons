"""Test hunter for deliberate Greatbow shots. Only emits normal controller inputs.

Motion IDs are species-specific observations in the listed Village quests.
A recovery estimate never guarantees that the next 4.8 seconds will be safe.
"""
from collections import deque
from math import hypot

from greatbow_field_tactics import STICKS

# Seconds to the observed danger period. Empty transitions, feints, burrows
# and known combo starters are deliberately absent from the opening table.
IMPACT = {
    807: {0: 1.2, 2: 1.7, 4: 1.1, 5: .2, 8: 1.6, 9: 2.1, 19: .35, 33: 1.95, 45: 1.4, 61: .2},
    910: {1: .8, 2: 1.95, 6: 1.8, 10: 1.7, 11: 2.6, 13: 1.7, 14: 1.7, 17: 1.,
          34: 1.8, 80: .8, 82: 1., 83: .7, 86: 2., 92: 1.3, 93: 3.1},
    1002: {0: .9, 2: 1., 3: 1.7, 4: 1.7, 5: 1., 6: 1.1, 7: 2., 8: 1.8,
           16: .3, 21: 1.1, 72: 1.7},
    1006: {1: .9, 5: 1.48, 7: 1.4, 9: 1.1, 10: 1.9, 11: .8, 55: 3.5, 61: 2.15, 69: .7, 70: .7},
    1020: {0: 2.2, 1: 2., 8: 1.4, 11: 2.1, 12: 2., 16: 1.9, 28: 1.9, 33: 2.1,
           45: .7, 46: 1.16, 47: 1.2, 48: 1.7, 49: 1.8, 54: 1., 55: 1.5, 106: .7, 107: .4},
    206: {1: .6, 6: .6, 10: .9, 20: 1.1, 31: .2, 86: .4, 95: 1.7, 96: 1.2},
}
# End of the attack's dangerous portion, while the monster is still in
# follow-through. A separate stop check rejects charges still travelling.
RECOVERY = {
    807: {0: 1.9, 2: 2.5, 4: 2., 5: 2.5, 8: 2.7, 9: 3.3, 19: 2.1, 33: 3.2},
    910: {1: 1.7, 2: 2.7, 6: 2.65, 10: 2.7, 11: 3.5, 13: 2.85, 14: 2.8,
          17: 1.9, 34: 2.8, 80: 1.6, 86: 3.1},
    1002: {0: 1.8, 2: 2.3, 3: 3., 4: 3.3, 5: 2., 6: 2.1, 7: 3.4, 8: 2.9,
           16: 3., 21: 2., 72: 2.85},
    1006: {1: 1.85, 5: 2., 7: 2.3, 9: 2.25, 10: 2.7, 11: 1.85, 55: 4.35, 61: 2.9, 69: 1.8, 70: 1.8},
    1020: {0: 3.2, 8: 2.2, 16: 3., 28: 2.7, 46: 2.05, 47: 2.05, 49: 3.1, 54: 1.95, 107: 1.5},
    206: {1: 1., 6: 1.55, 10: 1.6, 20: 2.2, 86: 2., 95: 2.55, 96: 2.25},
}
ROARS = {(807, (1, 0)): 2.05, (910, (1, 2)): 2.05, (1020, (1, 4)): 1.7}
DOWN = {807: {(10, 83)}, 409: {(10, 83)}, 206: {(10, 175)}}
READY = {(1, 0), (2, 0), (2, 1), (2, 3), (16, 12)}


class Punish:
    def __init__(self, quest):
        self.quest = quest
        self.motion = self.source = None
        self.since = self.until = self.last_roll = self.used = -10.
        self.history = deque()
        self.braced = None
        self.decisions = []
        self.attack = self.roar = None

    def observe(self, now, motion, mx, mz, present=True):
        """Observe every frame, including recovery, without reading future actions."""
        if not present or (self.history and now - self.history[-1][0] > .45):
            self.motion = self.source = self.attack = self.roar = None
            self.history.clear()
            self.until = -10.
        if not present:
            return
        self.history.append((now, mx, mz))
        while len(self.history) > 1 and self.history[1][0] <= now - .18:
            self.history.popleft()
        if motion != self.motion:
            old = self.motion
            self.motion, self.since = motion, now
            self.roar = ROARS.get((self.quest, motion))
            self.attack = IMPACT.get(self.quest, {}).get(motion[1]) if motion[0] == 7 else None
            neutral = motion[0] in (1, 2) or (self.quest == 206 and motion == (0, 1))
            if (neutral and self.roar is None and self.source and old == self.source[0]
                    and old[0] == 7 and now - self.source[1] >= IMPACT[self.quest][old[1]]):
                self.until = now + (2.9 if self.quest == 206 else 1.2)
            else:
                self.source = None
                self.until = -10.
            if motion[0] == 7 and motion[1] in RECOVERY.get(self.quest, {}):
                self.source = (motion, now)
            elif motion in DOWN.get(self.quest, ()):
                self.source = (motion, now)

    def opening(self, now):
        if not self.source or self.source[1] == self.used:
            return None
        motion, start = self.source
        if motion in DOWN.get(self.quest, ()):
            limit = 5.3 if self.quest == 206 else 1.7
            return "knockdown" if self.motion == motion and .08 <= now - start <= limit else None
        if self.motion == motion:
            if now - start < RECOVERY[self.quest][motion[1]]:
                return None
        elif now > self.until:
            return None
        t, x, z = self.history[0]
        _, mx, mz = self.history[-1]
        if now - t < .12 or hypot(mx-x, mz-z) > 320 * (now-t):
            return None
        return "follow-through" if self.motion == motion else "after attack"

    def choose(self, now, action, distance, drawn, stamina, stick, height, hp):
        """A fresh opening is required even if the previous shot connected."""
        if action not in READY or self.motion is None:
            return .06, ()
        if not drawn:
            return .57, ("X 7",)
        opening = self.opening(now)
        # Great Maccao's dedicated trip test permits one initial lure shot.
        # Keep it separate from scored attacks and never reuse it on an area change.
        if self.quest == 206 and not self.decisions and self.motion == (0, 1):
            opening = "lure"
        down = opening == "knockdown"
        if (opening and (135 if down else 250) <= distance <= 1450 and
                abs(height) <= 155 and stamina >= (320 if down else 380) and hp >= 35):
            source, self.used = (self.motion, self.since) if opening == "lure" else self.source
            self.decisions.append(dict(at=round(now, 3), reason=opening, source=source,
                                       since=round(self.used, 3), motion=self.motion,
                                       distance=round(distance), height=round(height),
                                       stamina=round(stamina, 1)))
            return .72, (stick + " 13", "R 45 10")
        if self.motion in DOWN.get(self.quest, ()):
            if distance > 1450:
                return .18, (stick + " 12",)
            return .08, ()
        age = now - self.since
        side = "STICK_" + STICKS[(STICKS.index(stick[6:]) + 2) % 8]
        threat = self.attack if self.attack is not None else self.roar
        if threat is not None and age < threat + .42:
            if (threat-.40 <= age and now-self.last_roll > 1.3 and stamina >= 175
                    and (distance < 1100 or self.roar is not None)):
                self.last_roll = now
                return .68, (side + " 18", "B 6 2")
            if distance < 1900:
                return .13, (side + " 9",)
        if distance > 1080:
            return .20, (stick + " 13",)
        if distance < 490:
            away = "STICK_" + STICKS[(STICKS.index(stick[6:]) + 3) % 8]
            return .16, (away + " 11",)
        return .11, ()

    def guard(self, now, draw, distance, stamina):
        if self.motion is None or self.braced == draw or stamina < 120:
            return ()
        age = now - self.since
        threat = self.attack if self.attack is not None else self.roar
        if threat is None or not (threat-.28 <= age <= threat+.18):
            return ()
        if distance > 1520 and self.roar is None:
            return ()
        self.braced = draw
        return ("B 5",)
