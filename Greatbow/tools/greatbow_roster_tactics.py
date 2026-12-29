"""Opening attack sequences for isolated Guild-style comparison runs.

Each action is (seconds until next input, buttons, frames held). The recorder
supplies a heading from the live camera. These are basic routes for measuring
contact and recovery under pressure, not optimal weapon rotations.
"""

NAMES = {7: "Great Sword", 8: "Sword and Shield", 9: "Hammer", 10: "Lance",
         11: "Heavy Bowgun", 12: "Magnet Spike", 13: "Light Bowgun", 14: "Long Sword",
         15: "Switch Axe", 16: "Gunlance", 17: "Bow", 18: "Dual Blades",
         19: "Hunting Horn", 20: "Insect Glaive", 21: "Charge Blade",
         25: "Tonfa", 26: "Greatbow"}
GUNNERS = {11, 13, 17, 26}

X, A, BOTH = (.43, "X", 6), (.43, "A", 6), (.48, "XA", 6)
STEP = (.58, "B", 5)
ROUTES = {
    7: [(1.76, "X", 88), (.78, "A", 8), STEP, (.87, "X", 12), STEP],
    8: [BOTH, X, X, A, A, X, STEP],
    9: [(.63, "X", 7), (.65, "X", 7), (.82, "X", 7), X, X, X, STEP],
    10: [A, A, X, STEP, X, A, A, STEP],
    12: [X, X, A, X, BOTH, X, X, STEP],
    14: [X, X, A, X, (.42, "R", 7), (.46, "R", 7), (.48, "R", 7), (.60, "R", 7)],
    15: [X, X, A, (.76, "R", 8), X, A, X, X, STEP],
    16: [X, X, X, A, (.75, "RA", 8), STEP],
    18: [(.40, "R", 7), X, X, A, BOTH, X, X, BOTH, STEP],
    19: [X, A, BOTH, X, A, (.95, "R", 9), STEP],
    20: [(.57, "RX", 7), (.52, "RA", 7), X, X, A, X, X, A, STEP],
    21: [X, (1.14, "A", 54), (.61, "RA", 8), BOTH, BOTH, BOTH, X, STEP],
    25: [X, X, X, A, X, X, BOTH, X, (.61, "RA", 7), X, STEP],
}


class Melee:
    def __init__(self, kind):
        self.kind = kind
        self.index = 0
        self.last = -10

    def choose(self, t, action, distance, drawn, stamina, stick):
        if action[0] >= 64:
            return .1, ()
        if distance > (285 if self.kind in (7, 10, 12, 14, 15, 16, 20, 21) else 240):
            if drawn and distance > 880 and action[0] in (1, 2):
                return .85, ("Y 6",)
            return .25, (stick + " 17",)
        if not drawn:
            return .55, (stick + " 13", "X 8 4")
        if t - self.last > 3:
            self.index = 0
        route = ROUTES[self.kind]
        wait, keys, frames = route[self.index % len(route)]
        self.index += 1
        self.last = t
        if (keys == "B" or (self.kind == 18 and keys == "R")) and stamina < 140:
            wait, keys, frames = X
        aim = stick + (" 12" if distance > 145 else " 6")
        return wait, (aim, *(f"{key} {frames} 3" for key in keys))
