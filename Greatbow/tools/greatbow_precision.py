"""Gamepad policy for Guild precision trials. No writes to game state."""
from greatbow_prepared import PreparedHunter
from greatbow_punish import READY

# Two input frames per simulation tick. Release near the middle of ready ticks 0..6.
PRECISION = f"R {2 * (24 + 120 + 3) + 1} 10"


class PrecisionHunter(PreparedHunter):
    def __init__(self, quest):
        super().__init__(quest, 0)
        self.priority = None

    def prioritize(self, now, action, drawn, distance, height, hp, stamina, slot, healer):
        """Called just before the item decision. Never override a pending drink."""
        self.priority = None
        if (not 0 < hp < 85 or not drawn or action not in READY or slot != 0 or
                healer.pending is not None or now < healer.grace or not self.motion or
                self.danger(now) or abs(height) > 125 or stamina < 400 or
                now - self.last_plant < 5 or now < self.cooldown):
            return False
        opening = self.opening(now)
        if opening == "knockdown":
            if not 210 <= distance <= 1150:
                return False
        else:
            # Avoid planting on a turn, a roar, or a charge that's still moving.
            if (opening not in ("after attack", "follow-through") or
                    not 670 <= distance <= 1250 or not self.stationary(now)):
                return False
            if hp < 35 and healer.used < 10 and now >= healer.retry:
                return False
        self.priority = (now, opening, self.source)
        return True

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        plan, self.priority = self.priority, None
        if not hp or not self.motion or action not in READY:
            return .08, ()
        if plan and now == plan[0] and self.source == plan[2] and drawn:
            self.used = plan[2][1]
            self.cooldown = now + .95
            self.events.append([round(now, 2), "low HP punish", hp, plan[1]])
            return .72, (stick + " 13", PRECISION)
        if hp < 35 and not self.danger(now):
            # Don't fall back to the old policy's stationary low-HP gamble.
            return self.choose(now, action, distance, drawn, stamina, stick, height, hp)
        wait, cmds = super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
        if cmds and cmds[-1] in ("R 45 10", "R 342 10"):
            cmds = (*cmds[:-1], PRECISION)
        return wait, cmds

    def technique_input(self, now, phase, tick, draws, shots, counters, stamina, distance):
        if phase == 3:
            # Steady Draw is for prolonged holds. A late poll must not trigger it.
            return ()
        return super().technique_input(now, phase, tick, draws, shots, counters, stamina, distance)
