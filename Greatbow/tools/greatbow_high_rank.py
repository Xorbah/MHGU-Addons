"""Gamepad decisions for the High Rank Greatbow test hunter, never a game hook."""
from math import hypot

from greatbow_field_tactics import STICKS, pivot
from greatbow_full_hunt import StyleHunter
from greatbow_punish import DOWN, READY


def art_slots(style):
    # The Lv 3 Greatbow supports rank III. Leave unavailable slots empty.
    if style not in range(6):
        raise ValueError("Unknown style")
    return (76, 79 if style in (0, 1, 4) else 0, 73 if style in (1, 4) else 0)


def lead_vector(dx, dz, history, since, tick):
    """Lead only consistent lateral travel. Never extrapolate a turn or teleport."""
    if tick < 72 or len(history) < 3:
        return dx, dz
    a, b, c = history[0], history[len(history)//2], history[-1]
    if a[0] < since or not .12 <= c[0]-a[0] <= .35:
        return dx, dz
    if min(b[0]-a[0], c[0]-b[0]) < .025:
        return dx, dz
    vx, vz = (c[1]-a[1])/(c[0]-a[0]), (c[2]-a[2])/(c[0]-a[0])
    first, second = (b[1]-a[1], b[2]-a[2]), (c[1]-b[1], c[2]-b[2])
    if first[0]*second[0] + first[1]*second[1] <= .65*hypot(*first)*hypot(*second):
        return dx, dz
    distance, speed = hypot(dx, dz), hypot(vx, vz)
    if distance < 175 or not 65 <= speed <= 1450:
        return dx, dz
    lateral = (vx*dz-vz*dx)/distance
    if abs(lateral) < 45:
        return dx, dz
    seconds = distance/4250 + min(.28, max(0, 120-tick)/30)
    offset = min(230, .22*distance, abs(lateral)*seconds)
    scale = offset/distance if lateral > 0 else -offset/distance
    return dx + dz*scale, dz - dx*scale


class Recovery:
    """Separate sheathing and drinking. An interrupted input does not spend a potion."""
    def __init__(self):
        self.previous = 100
        self.used = self.misses = 0
        self.low_since = self.pending = None
        self.retry = self.grace = 0.
        self.events = []

    def observe(self, now, hp, action):
        if self.pending is not None:
            if self.previous and hp-self.previous >= 20 and now-self.pending <= 5:
                self.events.append([round(now, 2), "restored", hp-self.previous])
                self.used += 1
                self.pending = None
                self.misses = 0
            elif not hp or action[0] >= 64 or now-self.pending > 5:
                self.events.append([round(now, 2), "unconfirmed", hp])
                self.pending = None
                self.misses += 1
                self.retry = now + min(12, 2*self.misses)
        if not hp or hp >= 55:
            self.low_since = None
            if not hp:
                self.grace = now+2
        elif self.low_since is None:
            self.low_since = now
        self.previous = hp

    def choose(self, now, hp, action, drawn, distance, stick, threat, apart=False):
        if not hp or self.low_since is None or self.used >= 10 or now < self.grace:
            return None
        if self.pending is not None:
            return .1, ()
        if now < self.retry or action not in READY - {(16, 12)}:
            return None
        elapsed = now-self.low_since
        if elapsed >= 10:
            # Leave room for the next punish even when every heal was interrupted.
            self.low_since = now
            self.retry = now+6
            return None
        if drawn:
            if threat and not apart:
                return None
            return .38, ("Y 7",)
        if not apart and (threat or (distance < 920 and elapsed < 5)):
            side = STICKS[(STICKS.index(stick[6:])+3) % 8]
            return .27, ("STICK_"+side+" 17",)
        self.pending = now
        self.events.append([round(now, 2), "drink", hp])
        return .36, ("Y 8",)


class FieldHunter(StyleHunter):
    def __init__(self, quest, style):
        super().__init__(quest, style)
        self.arts = art_slots(style)
        self.meters = (0,)*6
        self.last_art = self.last_plant = self.last_follow = -20.
        self.last_draw = 0
        self.cooldown = 0.
        self.events = []
        self.leads = 0
        self.turn_source = None

    def observe(self, now, motion, mx, mz, present=True):
        super().observe(now, motion, mx, mz, present)
        if not present:
            self.counter_until = -1

    def danger(self, now):
        impact = self.attack if self.attack is not None else self.roar
        return impact is not None and now-self.since < impact+.32

    def aim(self, dx, dz, yaw, tick):
        if self.motion is None or self.motion in DOWN.get(self.quest, ()):
            return pivot(dx, dz, yaw)
        x, z = lead_vector(dx, dz, self.history, self.since, tick)
        self.leads += (x, z) != (dx, dz)
        return pivot(x, z, yaw)

    def technique_input(self, now, phase, tick, draws, shots, counters, stamina, distance):
        before = self.counter
        result = super().technique_input(now, phase, tick, draws, shots, counters, stamina, distance)
        if self.counter != before:
            self.events.append([round(now, 2), "opportunity", self.counter])
        if draws != self.last_draw:
            self.last_draw = draws
            self.last_plant = now
            if now <= self.counter_until:
                self.events.append([round(now, 2), "replant", draws])
            self.counter_until = -1
        if self.style == 1 and phase == 4:
            if (shots and shots != self.last_follow and 2 <= tick <= 12 and
                    distance < 610 and (not self.danger(now) or distance < 310)):
                self.last_follow = shots
                self.events.append([round(now, 2), "riposte input", shots])
                return ("A 6",)
            return ()
        return result

    def stationary(self, now):
        if len(self.history) < 2 or now-self.since < .24:
            return False
        t, x, z = self.history[0]
        end, mx, mz = self.history[-1]
        return .12 <= end-t <= .35 and hypot(mx-x, mz-z) <= 245*(end-t)

    def opening(self, now):
        # Turn cues are not attacks. Never pass a turn back to the attack table.
        if self.turn_source is not None and self.source == self.turn_source:
            self.source = None
        normal = super().opening(now)
        if normal:
            return normal
        if self.danger(now) or not self.stationary(now) or self.since == self.used:
            return None
        # A stopped turn or the end of a rush is preferable to a moving charge.
        cues = {807: {(2, 2), (1, 3)}, 1002: {(2, 3), (2, 2), (1, 3)},
                1006: {(2, 3), (2, 0), (1, 10), (1, 3)}}
        if self.motion in cues.get(self.quest, ()) and now-self.last_plant >= 5:
            self.source = self.turn_source = (self.motion, self.since)
            return "settled turn"
        return None

    def art_key(self, now, distance):
        if now-self.last_art < 2.5:
            return None
        order = (2, 0, 1) if 450 <= distance <= 690 else (0, 1)
        for i in order:
            if self.arts[i] and self.meters[i] >= self.meters[i+3] > 0:
                return ("UP", "RIGHT", "DOWN")[i]
        return None

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        if not self.motion or not hp:
            return .09, ()
        if action[0] >= 64:
            self.counter_until = -1
            return .1, ()
        if action not in READY:
            # Adept's 174 is a run-out. Drawing here consumes the input without a plant.
            return .06, ()
        if self.quest == 1006 and self.motion == (7, 5) and self.danger(now):
            # Rajang can reach the opposite side of the zone with the beam.
            side = "STICK_"+STICKS[(STICKS.index(stick[6:])+2) % 8]
            if 1.10 <= now-self.since <= 1.64 and now-self.last_roll > 1.35 and stamina >= 175:
                self.last_roll = now
                return .67, (side+" 18", "B 6 2")
            return .16, (side+" 12",)
        if not drawn:
            return .58, ("X 7",)
        if slot != 0 and self.coat_tries < 4 and now > self.counter_until:
            if now-self.last_load < 2:
                return .12, ()
            self.coat_tries += 1
            self.last_load = now
            return 1.2, ("X 9 1", "A 9 1")
        if now <= self.counter_until and 135 <= distance <= 1450 and abs(height) < 155:
            if stamina >= 250 and (hp >= 35 or not self.danger(now)):
                self.events.append([round(now, 2), "counter input", self.counter])
                return .54, (stick+" 12", "R 40 9")
        # Counter opportunities expire on their own or on a confirmed draw.
        if now <= self.counter_until and self.danger(now):
            return self.choose(now, action, distance, drawn, stamina, stick, height, hp)
        if now < self.cooldown:
            return .08, ()
        opening = self.opening(now)
        safe = not self.danger(now) and (opening or self.stationary(now))
        if safe and 240 <= distance <= 1170 and abs(height) <= 140 and stamina >= 360:
            key = self.art_key(now, distance)
            if key:
                self.last_art = now
                self.events.append([round(now, 2), "art input", key])
                return .87, (stick+" 12", key+" 8 17")
        if (self.quest in (1002, 1006) and self.motion[0] in (1, 2)
                and self.motion not in ((2, 26), (2, 24)) and not self.danger(now)
                and 650 <= distance <= 1470 and abs(height) <= 155 and hp >= 35
                and stamina >= 380 and now-self.last_plant > 7 and self.used != self.since):
            self.used = self.since
            self.events.append([round(now, 2), "approach", self.motion])
            self.cooldown = now+.95
            return .72, (stick+" 13", "R 45 10")
        if hp < 35 and safe and 390 <= distance <= 1200 and abs(height) <= 135 and stamina >= 360:
            if now-self.last_plant >= 6 and self.since != self.used:
                self.used = self.since
                self.events.append([round(now, 2), "low health opening", hp])
                self.cooldown = now+.95
                return .72, (stick+" 13", "R 45 10")
        wait, commands = self.choose(now, action, distance, drawn, stamina, stick, height, hp)
        if "R 45 10" in commands and stamina >= 535 and distance > 610:
            if ((self.style == 0 and self.motion[0] != 10) or
                    (self.style == 4 and counters[12] == counters[14])):
                commands = (commands[0], "R 342 10")
        return wait, commands
