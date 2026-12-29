"""Decision layer for full-quest Greatbow style comparisons.

The local recorder supplies current observations and sends the returned
button presses. This module has no write access to the game or hunter saves.
"""
from greatbow_matchups import Matchup
from greatbow_punish import READY

STYLES = ("Guild", "Striker", "Aerial", "Adept", "Alchemy", "Valor")


class StyleHunter(Matchup):
    def __init__(self, quest, style):
        super().__init__(quest)
        if style not in range(len(STYLES)):
            raise ValueError("Unknown Hunter Style")
        self.style = style
        self.technique = self.follow = self.counter = -1
        self.counter_until = -1
        self.coat_tries = 0
        self.last_load = -10

    def technique_input(self, now, phase, tick, draws, shots, counters, stamina, distance):
        if self.style == 3 and counters[7] > 0 and self.counter != counters[7]:
            self.counter, self.counter_until = counters[7], now + 3.4
        if self.style == 2 and counters[5] > 0 and self.counter != counters[5]:
            self.counter, self.counter_until = counters[5], now + 3.4
        if self.style == 5 and counters[10] > 0 and self.counter != counters[10]:
            self.counter, self.counter_until = counters[10], now + 3.4
        if phase == 4 and shots and shots != self.follow and 2 <= tick <= 11:
            self.follow = shots
            if (self.style == 1 and distance < 480) or (self.style == 2 and distance < 850):
                return ("A 5",)
        if draws != self.technique:
            if ((self.style == 0 and phase == 3 and 24 <= tick <= 49) or
                    (self.style == 4 and phase == 2 and 20 <= tick <= 70 and counters[12] > counters[14]) or
                    (self.style == 5 and phase == 2 and 20 <= tick <= 70 and stamina >= 370)):
                self.technique = draws
                return ("A 5",)
        return ()

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        if self.motion is None:
            return .08, ()
        if drawn and action in READY:
            if slot != 0 and self.coat_tries < 4 and now - self.last_load > 2:
                self.coat_tries += 1
                self.last_load = now
                return 1.1, ("X 9 1", "A 9 1")
            if self.motion == (1, 3) and self.quest == 206:
                if distance > 300:
                    return .24, (stick + " 16",)
                return .86, (stick + " 15", "A 8 9")
        if (drawn and now <= self.counter_until and action in READY | {(1, 174), (1, 266)}
                and 135 <= distance <= 1450 and abs(height) <= 155 and stamina >= 250 and hp >= 35):
            self.counter_until = -1
            self.used = self.source[1] if self.source else self.used
            self.decisions.append(dict(at=round(now, 3), reason="style follow-up",
                                       motion=self.motion, distance=round(distance)))
            return .72, (stick + " 13", "R 45 10")
        wait, commands = self.choose(now, action, distance, drawn, stamina, stick, height, hp)
        if "R 45 10" in commands and stamina >= 535 and distance > 610:
            # Hold for the existing Steady Draw or the first Alchemy dose.
            if ((self.style == 0 and self.motion[0] != 10) or
                    (self.style == 4 and counters[12] == counters[14])):
                commands = (commands[0], "R 342 10")
        return wait, commands
