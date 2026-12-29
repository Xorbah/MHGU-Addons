"""Guild ranged test hunter for the local field recorder. Outputs gamepad inputs only."""
from math import atan2, degrees

RANGES = {26: 1450, 17: 1000, 11: 1350}
STICKS = ("UP", "UPLEFT", "LEFT", "DOWNLEFT", "DOWN", "DOWNRIGHT", "RIGHT", "UPRIGHT")
# Great Maccao motions observed before impacts in the Village 2 hunt.
WINDUPS = {(1, 0): 1.79, (4, 24): .69, (2, 2): .06, (7, 61): 0,
           (7, 33): 1.62, (7, 4): .7, (7, 9): 1.83, (7, 19): .12}


def delta(angle):
    return (angle + 180) % 360 - 180


def steer(dx, dz, camera):
    heading = degrees(atan2(dx, dz))
    i = round(delta(heading - camera) / 45)
    return "STICK_" + STICKS[i % 8], delta(heading - camera - 45 * i)


def pivot(dx, dz, yaw):
    error = delta(degrees(atan2(dx, dz)) - yaw * 360 / 65536)
    if abs(error) < 1.5:
        return ()
    direction = "LEFT" if error > 0 else "RIGHT"
    return (f"STICK_{direction} {min(10, round(abs(error) * 4))}",)


class Tactics:
    def __init__(self, kind):
        self.kind = kind
        self.roll = -10
        self.coat_at = self.load_at = -10
        self.coated = self.reloading = False
        self.shots = 0
        self.previous = None
        self.last_trim = -10

    def observe(self, action, ammo):
        if self.kind != 11:
            self.coated |= ammo == 0
        elif action != self.previous:
            if action == (16, 1):
                self.reloading = True
            elif action[0] >= 64 or action == (16, 4):
                self.reloading = False
                self.shots = 0
            elif action == (16, 5):
                self.shots = max(0, self.shots - 1)
            elif self.reloading and action in ((1, 0), (2, 0), (2, 1)):
                self.shots = 5
                self.reloading = False
        self.previous = action

    def choose(self, t, action, motion, age, distance, drawn, ammo, stamina, stick, error):
        """Return wait in seconds and buttons. Caller handles navigation, potions and active plants."""
        ready = action in ((1, 0), (2, 0), (2, 1), (2, 3), (16, 12))
        if not ready:
            return .08, ()
        # Great Maccao sleeps below the crest in Area 8. Close before firing
        # so level shots clear the hill and the hunter doesn't roll away.
        sleeping = motion == (1, 3)
        if sleeping and distance > 300:
            return .24, (stick + " 16",)
        if not drawn:
            return .65, ("X 7",)
        if sleeping and self.kind != 11:
            return .8, (stick + " 16", "A 8 9")
        if self.kind != 11 and not self.coated and ammo != 0 and t - self.coat_at > 2:
            self.coat_at = t
            return 1.15, ("X 9 1", "A 9 1")
        cue = WINDUPS.get(motion)
        if (not sleeping and stamina >= 175 and t - self.roll >= 3.2 and
                (distance < 285 or (distance < 670 and cue is not None and cue - .12 <= age < cue + .32))):
            self.roll = t
            side = (STICKS.index(stick[6:]) + 3) % 8
            return .86, ("STICK_" + STICKS[side] + " 20", "B 7 3")
        if self.kind == 11 and self.shots <= 0 and t - self.load_at > 2.1:
            self.load_at = t
            return .60, ("X 7",)
        if distance > RANGES[self.kind]:
            return .28, (stick + " 18",)
        if self.kind != 26 and abs(error) > 7 and t - self.last_trim > 1.6:
            self.last_trim = t
            return .27, (("RSTICK_LEFT " if error > 0 else "RSTICK_RIGHT ") + str(min(10, round(abs(error) / 2))),)
        if self.kind == 11:
            return .52, (stick + " 12", "A 7 9")
        if stamina < (310 if self.kind == 26 else 125):
            return .25, ()
        return (1.1 if self.kind == 26 else 1.28), (stick + " 14", "R 45 12" if self.kind == 26 else "R 66 12")
