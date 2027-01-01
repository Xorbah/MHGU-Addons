"""Optional defensive layer for the isolated Guild hunt recorder.

Only issues ordinary gamepad commands. All times are seconds since the
first observation of a motion, not reads of the monster's next action.
"""
from greatbow_field_tactics import STICKS
from greatbow_high_rank import Recovery
from greatbow_prepared import lateral
from greatbow_punish import IMPACT, READY, ROARS

# Long-range attacks may reach a hunter outside normal melee range.
RANGED = {807: {2, 8, 9, 19}, 1002: {3, 4, 5, 15, 16, 71, 72},
          1006: {1, 5, 9, 54}}
WINDUP = {807: {2: 1.51, 8: 1.54, 31: .86},
          1002: {3: 1.65, 4: 1.69, 5: 1.06, 8: 1.81, 15: .28, 71: 1.24, 72: 1.69},
          1006: {5: 1.56, 10: 1.94, 69: .74, 70: .74}}
DRINK = {(1, 85), (1, 87)}


def impact(quest, motion, distance):
    """Estimate contact using range at windup, never the shrinking current range."""
    if motion[0] != 7:
        if quest == 807 and motion == (4, 24):
            return .85
        return ROARS.get((quest, motion))
    move = motion[1]
    if quest == 1006:
        if move == 9:
            return min(.92, .12 + distance / 3300)
        if move == 11:
            return .33 if distance < 630 else .85
        if move == 1:
            return min(1.45, .32 + distance / 2900)
        if move == 54:
            return min(3.4, .83 + distance / 1050)
    if quest == 807 and move == 19:
        return min(1.1, max(.17, (distance - 240) / 2200))
    return WINDUP[quest].get(move, IMPACT[quest].get(move))


class Survival(Recovery):
    def __init__(self, quest):
        super().__init__()
        if quest not in WINDUP:
            raise ValueError("No measured defensive timings for this quest")
        self.quest = quest
        self.motion = self.contact = self.braced = None
        self.last_seen = self.last_roll = self.sheathe = -10.
        self.evaded = self.carted = False
        self.previous_action = None
        self.decisions = []

    def observe_target(self, now, motion, distance, present):
        if not present or now - self.last_seen > .45:
            self.motion = self.contact = None
        if not present:
            return
        if motion != self.motion:
            self.motion, self.evaded = motion, False
            delay = impact(self.quest, motion, distance)
            self.contact = None if delay is None else now + delay
        self.last_seen = now

    def imminent(self, now, distance, lead):
        if self.contact is None or not -.045 <= self.contact - now <= lead:
            return False
        long_range = self.motion[0] == 7 and self.motion[1] in RANGED[self.quest]
        return distance <= (3000 if long_range else 1520)

    def record(self, now, kind, distance):
        self.decisions.append([round(now, 3), kind, self.motion, round(distance),
                               round(self.contact - now, 3)])

    def guard(self, now, draw, distance, stamina):
        # Called only while planted. Allow input latency within the 15-frame window.
        if stamina < 120 or self.braced == draw or not self.imminent(now, distance, .175):
            return ()
        self.braced = draw
        self.record(now, "brace", distance)
        return ("B 5",)

    def evade(self, now, action, distance, stamina, stick, last_roll):
        # Called only when free to move. Keep the path clear of the next plant.
        if (action not in READY or self.pending is not None or self.evaded or
                now - max(last_roll, self.last_roll) < .85 or
                not self.imminent(now, distance, .56)):
            return None
        side = lateral(stick)
        if stamina < 180 or self.contact - now > .32:
            return .09, (side + " 8",)
        self.evaded = True
        self.last_roll = now
        self.record(now, "evade", distance)
        return .68, (side + " 18", "B 6 2")

    def observe(self, now, hp, action):
        if not hp:
            self.carted = True
            self.grace = now + 2
            self.retry = self.misses = 0
        if self.pending is not None:
            gain = hp - self.previous
            drinking = action in DRINK or self.previous_action in DRINK
            if self.previous and gain >= 20 and drinking and now - self.pending <= 5:
                self.events.append([round(now, 2), "restored", gain])
                self.used += 1
                self.pending = None
                self.misses = 0
            elif not hp or action[0] >= 64 or now - self.pending > 5:
                self.events.append([round(now, 2), "unconfirmed", hp])
                self.pending = None
                if hp:
                    self.misses += 1
                    self.retry = now + min(4, .7 * self.misses)
        if not hp or hp >= (66 if self.carted else 100):
            self.low_since = None
        elif self.low_since is None:
            self.low_since = now
        self.previous, self.previous_action = hp, action

    def needs_heal(self, now):
        return self.low_since is not None and self.used < 10 and now >= self.grace

    def choose(self, now, hp, action, drawn, distance, stick, threat, apart=False):
        if self.pending is not None or action in DRINK:
            return .1, ()
        if not hp or not self.needs_heal(now) or action not in READY - {(16, 12)}:
            return None
        if now < self.retry and hp > 50:
            return None
        # Clear the attack line before committing to the potion animation.
        unsafe = not apart and (threat or self.imminent(now, distance, 1.6))
        if drawn and not unsafe:
            if now - self.sheathe < .75:
                return .12, ()
            self.sheathe = now
            return .35, ("Y 7",)
        needed = 1150 if now - self.low_since < 4 else 780
        if unsafe or (not apart and distance < needed) or now < self.retry:
            side = STICKS[(STICKS.index(stick[6:]) + 3) % 8]
            return .16, ("STICK_" + side + " 11",)
        self.pending = now
        self.events.append([round(now, 2), "drink", hp])
        return .36, ("Y 8",)
