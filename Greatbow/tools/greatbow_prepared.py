"""Gamepad-only tactics for the camp-start High Rank comparison."""
from greatbow_field_tactics import STICKS
from greatbow_high_rank import FieldHunter, Recovery, art_slots
from greatbow_punish import READY
from greatbow_roster_tactics import NAMES


def loadout(kind, style):
    if kind == 26:
        return art_slots(style)
    if kind not in NAMES or style:
        raise ValueError("Comparison hunters must use Guild")
    # Guild has two slots. Common Arts keep the same defensive options across classes.
    return (2, 1, 0)


def lateral(stick):
    return "STICK_" + STICKS[(STICKS.index(stick[6:]) + 2) % 8]


class PreparedRecovery(Recovery):
    def observe(self, now, hp, action):
        super().observe(now, hp, action)
        # A single Diablos hit can exceed the old 55 HP threshold.
        if 55 <= hp < 85:
            if self.warning is None:
                self.warning = now
            self.low_since = self.warning
        else:
            self.warning = None

    def __init__(self):
        super().__init__()
        self.warning = None


class PreparedHunter(FieldHunter):
    def __init__(self, quest, style):
        super().__init__(quest, style)
        self.end_rush = self.air = self.last_landing = self.last_side = -100.
        self.below = False
        self.last_support = -1
        self.brew_start = self.load_start = 0

    def cart(self, counters):
        self.brew_start, self.load_start = counters[12:14]
        self.air = self.end_rush = -100.

    def has_dose(self, counters):
        return counters[12] - self.brew_start > counters[13] - self.load_start

    def observe(self, now, motion, mx, mz, present=True):
        old = self.motion
        super().observe(now, motion, mx, mz, present)
        if not present or old is None:
            self.end_rush = self.air = -100.
            self.below = False
        elif self.quest == 1002 and motion != old and old in ((7, 3), (7, 4), (7, 15), (7, 16), (7, 71), (7, 72),
                                      (2, 7), (2, 8)):
            self.end_rush = now

    def danger(self, now):
        if self.quest == 1002 and (self.below or self.motion in ((2, 7), (2, 8))):
            return True
        return super().danger(now)

    def defensive_art(self, now, distance, action, drawn, stick):
        if not drawn or action not in READY or now - self.last_art < 2:
            return ()
        if not self.danger(now) or distance > 1650:
            return ()
        for i, key in enumerate(("UP", "RIGHT")):
            if self.meters[i] >= self.meters[i+3] > 0:
                self.last_art = now
                self.events.append([round(now, 2), "evade art input", i])
                return (lateral(stick)+" 18", key+" 6 2")
        return ()

    def landing(self, now, action, drawn, stick, distance, height, stamina):
        if self.style != 2:
            return ()
        if action == (1, 236):
            self.air = now
            return ()
        if action[0] >= 64 or not drawn:
            self.air = -100.
        if (now-self.air > 1.5 or now-self.last_landing < .22 or
                action not in READY | {(1, 266)} or stamina < 250 or
                abs(height) > 175 or not 110 <= distance <= 2050):
            return ()
        self.last_landing = now
        self.events.append([round(now, 2), "landing stick", round(distance)])
        return (stick+" 13", "R 24 5")

    def technique_input(self, now, phase, tick, draws, shots, counters, stamina, distance):
        old_draw = self.last_draw
        buttons = super().technique_input(now, phase, tick, draws, shots, counters, stamina, distance)
        if draws != old_draw:
            self.air = -100.
        # A dose is spent on release even when its projectile misses.
        # The activation counter alone cannot tell whether one is available.
        if self.style == 4 and phase == 2 and 14 <= tick <= 84:
            if self.last_support != draws and self.has_dose(counters):
                self.last_support = draws
                self.events.append([round(now, 2), "load dose", draws])
                return ("A 7",)
            return ()
        return buttons

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        if self.motion is None or action not in READY or not hp:
            return .08, ()
        if self.quest == 1002:
            age = now - self.since
            if self.below or self.motion in ((2, 7), (2, 8)):
                return .14, (lateral(stick)+" 10",)
            if self.motion in ((7, 3), (7, 4), (7, 15), (7, 16), (7, 71), (7, 72)):
                if not self.stationary(now) or age < 1.95:
                    if distance < 1070 and stamina >= 200 and now-self.last_side >= 1.45:
                        self.last_side = now
                        return .56, (lateral(stick)+" 21", "B 6 2")
                    return .16, (lateral(stick)+" 11",)
                self.end_rush = now
            if (drawn and (slot == 0 or self.coat_tries >= 4) and
                    now-self.end_rush < 1.35 and self.stationary(now) and
                    315 <= distance <= 1660 and abs(height) < 150 and not self.danger(now)
                    and hp >= 35 and stamina >= 360 and now-self.last_plant > 3):
                self.end_rush = -100.
                self.events.append([round(now, 2), "charge recovery", round(distance)])
                return .65, (stick+" 13", self.draw_button(counters, stamina))
        if (self.style == 2 and drawn and distance < 430 and stamina >= 475
                and now-self.last_roll > 4 and now > self.counter_until and abs(height) <= 105):
            self.last_roll = now
            self.events.append([round(now, 2), "contact vault", round(distance)])
            return .46, (stick+" 21", "B 6 4")
        wait, cmds = super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
        if self.style == 4 and cmds and cmds[-1] in ("R 45 10", "R 342 10"):
            cmds = (*cmds[:-1], self.draw_button(counters, stamina))
        return wait, cmds

    def draw_button(self, counters, stamina):
        # 24 plant + 120 draw + 15 hold ticks, two input frames per tick.
        if self.style == 4 and not self.has_dose(counters) and stamina >= 445:
            return "R 340 10"
        return "R 45 10"
