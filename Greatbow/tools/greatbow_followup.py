"""Gamepad decisions for Aerial landings and Alchemy support shots.

Uses current observations only. All aiming goes through the normal stick.
"""
from math import atan2, degrees, hypot

from greatbow_field_tactics import delta
from greatbow_prepared import PreparedHunter
from greatbow_punish import READY


class FollowupHunter(PreparedHunter):
    def __init__(self, quest, style):
        if style not in (2, 4):
            raise ValueError("Expected Aerial or Alchemy")
        super().__init__(quest, style)
        self.dose = False
        self.loaded = self.attempt = None
        self.brews = self.loads = self.fired = 0
        self.last_try = -10.
        self.line = None
        self.touch = None
        self.art_draw = False

    def cart(self, counters):
        super().cart(counters)
        self.dose = False
        self.loaded = self.touch = self.line = None
        self.brews, self.loads = counters[12:14]

    def sample(self, dx, dz, height, yaw, art, draws, shots, counters):
        # A load is provisional. Only releasing the loaded arrow spends the
        # dose. An interrupted draw may be retried without brewing a new one.
        if shots > self.fired and self.loaded is not None:
            self.dose = False
            self.loaded = None
        self.fired = shots
        if self.loaded is not None and self.loaded != draws:
            self.loaded = None
        if counters[12] > self.brews:
            self.dose = True
        if counters[13] > self.loads:
            self.loaded = draws
        self.brews, self.loads = counters[12:14]
        self.art_draw = art
        self.line = (hypot(dx, dz), height, delta(degrees(atan2(dx, dz))-yaw*360/65536))

    def has_dose(self, counters):
        return self.dose

    def technique_input(self, now, phase, tick, draws, shots, counters, stamina, distance):
        if self.style == 2:
            if draws != self.last_draw:
                self.touch = None
            result = super().technique_input(now, phase, tick, draws, shots, counters, stamina, distance)
            # Skip an optional A input at exhaustion. A queued shot can
            # still trigger the game's automatic vault.
            return () if phase == 4 and stamina < 260 else result
        if draws != self.last_draw:
            self.last_draw, self.last_plant = draws, now
        if (phase != 2 or not 97 <= tick <= 115 or not self.dose or self.loaded is not None
                or self.below or self.art_draw or not self.line or self.motion is None):
            return ()
        reach, height, error = self.line
        if not 220 <= reach <= 2050 or abs(height) > 130 or abs(error) > 11 or stamina < 65:
            return ()
        if self.attempt == draws and now-self.last_try < .22:
            return ()
        self.attempt, self.last_try = draws, now
        self.events.append([round(now, 2), "support input", draws, tick, round(reach), round(error)])
        return ("A 6",)

    def landing(self, now, action, drawn, stick, distance, height, stamina):
        if self.style != 2:
            return ()
        if action == (1, 236):
            self.air, self.touch = now, None
            return ()
        if (not drawn or action[0] >= 64 or action[0] == 4 or self.motion is None
                or now-self.air > 1.5):
            self.touch = None
            self.air = -100.
            return ()
        if action == (1, 266) and self.touch is None:
            self.touch = now
        if (self.touch is None or action not in READY | {(1, 266)} or self.below
                or abs(height) > 175 or distance > 2050 or stamina < 155):
            return ()
        # Steer through touchdown. Keep the release buffer clear until late
        # recovery so the input does not become another dodge or sheathe.
        if now-self.last_landing < .16:
            return ()
        self.last_landing = now
        if now-self.touch < .64 and action == (1, 266):
            return (stick+" 11",)
        self.events.append([round(now, 2), "landing input", round(distance), round(stamina)])
        return (stick+" 12", "R 21 2")

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        if (self.style == 2 and now-self.air <= 1.5 and self.touch is not None
                and drawn and hp and action in READY):
            return .05, ()
        if (self.style == 4 and drawn and self.motion and action in READY and hp >= 40
                and (slot == 0 or self.coat_tries >= 4) and not self.below
                and not self.danger(now) and self.stationary(now) and self.motion[0] in (0, 1, 2)
                and 450 <= distance <= 1540 and abs(height) <= 115 and stamina >= 455
                and now-self.last_plant > 6 and now >= self.cooldown and self.used != self.since):
            self.used, self.cooldown = self.since, now+.95
            self.events.append([round(now, 2), "stationary target", round(distance)])
            return .72, (stick+" 13", self.draw_button(counters, stamina))
        return super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
