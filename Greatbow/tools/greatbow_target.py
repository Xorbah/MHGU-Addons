"""Guild test-hunter planning for HR Rathian, Rajang and Diablos.

Only observed positions, actions and gamepad inputs are used. The weapon sets
the actual pivot rate, travel limits, release timing and projectile path.
"""
from math import atan2, degrees, hypot, sqrt

from greatbow_cue import CueHunter, START
from greatbow_field_tactics import delta, pivot, steer
from greatbow_prepared import lateral
from greatbow_punish import DOWN, READY

# Observed rush / leap motions. Reassess at the end, never extrapolate a burrow.
RUSH = {807: {0, 4, 19}, 1006: {1, 9, 55, 61, 69, 70}, 1002: {3, 4, 15, 16, 71, 72}}
RECOVERIES = {807: {2, 8, 9, 33}, 1006: {5, 7, 10, 11}, 1002: {1, 5, 8, 21}}
ARROW_SPEED = 4250.0  # estimated horizontal game units per second


def track(history, since):
    """Fit the last two segments separately. Reject stops, reversals and gaps."""
    if len(history) < 3:
        return None
    a, b, c = history[0], history[len(history)//2], history[-1]
    if a[0] < since or not .12 <= c[0] - a[0] <= .35:
        return None
    speeds = []
    for start, end in ((a, b), (b, c)):
        dt = end[0] - start[0]
        if not .025 <= dt <= .23:
            return None
        speeds.append(((end[1]-start[1])/dt, (end[2]-start[2])/dt))
    (ux, uz), (vx, vz) = speeds
    u, v = hypot(ux, uz), hypot(vx, vz)
    if min(u, v) < 55 or max(u, v) > min(1850, 2.2*min(u, v)) or ux*vx+uz*vz < .85*u*v:
        return None
    return .35*ux+.65*vx, .35*uz+.65*vz


def intercept(dx, dz, velocity, tick):
    """Predict near-term bearing and time of flight, with bounded lateral lead."""
    distance = hypot(dx, dz)
    if velocity is None or distance < 210:
        return dx, dz
    vx, vz = velocity
    lateral_speed = (vx*dz-vz*dx)/distance
    if abs(lateral_speed) < 45:
        return dx, dz
    # Re-evaluate over a short horizon during the 4.8 s plant and draw.
    wait = min(.42, max(0, 120-tick)/30)
    x, z = dx+wait*vx, dz+wait*vz
    if x*dx+z*dz < .35*distance**2:
        return dx, dz
    gap = ARROW_SPEED**2 - vx*vx - vz*vz
    if gap <= 0:
        return dx, dz
    dot = x*vx+z*vz
    flight = (dot+sqrt(dot*dot+gap*(x*x+z*z)))/gap
    lead = wait + min(.44, flight)
    forward = max(.5*distance, distance + lead*(vx*dx+vz*dz)/distance)
    offset = max(-.30, min(.30, lateral_speed*lead/forward))
    return dx+dz*offset, dz-dx*offset


class TargetHunter(CueHunter):
    def __init__(self, quest):
        if quest not in RUSH:
            raise ValueError("Unsupported field matchup")
        super().__init__(quest)
        self.stopped_at = -100.
        self.bearing = None
        self.aim_changes = 0
        self.last_window = None

    def observe(self, now, motion, mx, mz, present=True):
        old = self.motion
        gap = bool(self.history and now-self.history[-1][0] > .45)
        super().observe(now, motion, mx, mz, present)
        if not present or gap or self.below:
            self.stopped_at = -100.
            self.bearing = self.last_window = None
        elif old and old != motion and old[0] == 7 and old[1] in RUSH[self.quest]:
            self.stopped_at = now

    def forecast(self, dx, dz, tick):
        if self.below or not self.motion or self.motion in DOWN.get(self.quest, ()):
            return dx, dz
        return intercept(dx, dz, track(self.history, self.since), tick)

    def face(self, dx, dz, camera):
        # Called before a plant. Keep the original stick for walking and evasion.
        self.bearing = (dx, dz, camera)

    def aim(self, dx, dz, yaw, tick):
        if self.below or not self.motion:
            return ()
        x, z = self.forecast(dx, dz, tick)
        self.leads += (x, z) != (dx, dz)
        # A monster passing behind the stake can flip the sign of the error
        # each frame. Do not chase it into a stop at the edge of the pivot.
        error = delta(degrees(atan2(x, z))-yaw*360/65536)
        if abs(error) > 105 or hypot(dx, dz) < 90:
            return ()
        cmd = pivot(x, z, yaw)
        if cmd:
            self.aim_changes += 1
        return cmd

    def window(self, now, distance, height):
        if not self.motion or self.below or self.danger(now) or abs(height) > 145:
            return None
        if self.motion in DOWN.get(self.quest, ()):
            return "knockdown" if 210 <= distance <= 1360 and self.opening(now) else None
        if self.motion in ((2, 7), (2, 8), (2, 24), (2, 26)):
            return None
        if not 530 <= distance <= 1660:
            return None
        age = now-self.since
        stopped = self.stationary(now)
        if self.motion[0] == 7:
            move = self.motion[1]
            if move in RUSH[self.quest]:
                if self.quest == 807 or not stopped or age < 1.95:
                    return None
                return "rush stopped"
            if move in RECOVERIES[self.quest] and stopped:
                return "attack recovery"
            return self.opening(now) if stopped else None
        if stopped and now-self.stopped_at < 1.4 and self.motion[0] in (1, 2):
            return "after rush"
        recovery = self.opening(now)
        if recovery in ("after attack", "follow-through") and stopped:
            return recovery
        if (self.motion[0] in (1, 2) and stopped and age >= .28 and
                distance >= (1090 if self.quest == 807 else 740)):
            return "distant stop"
        return None

    def prioritize(self, now, action, drawn, distance, height, hp, stamina, slot, healer):
        self.priority = None
        if hp >= 85 or not drawn or action not in READY:
            return False
        if hp < 35 and self.motion not in DOWN.get(self.quest, ()):
            return False
        if not self.window(now, distance, height):
            return False
        return super().prioritize(now, action, drawn, distance, height, hp, stamina, slot, healer)

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        args = (now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
        if (not self.motion or action not in READY or not hp or not drawn or
                (slot != 0 and self.coat_tries < 4) or self.danger(now) or self.below):
            return super().play(*args)
        reason = self.window(now, distance, height)
        priority = self.priority and self.priority[0] == now
        if (reason and (hp >= 35 or priority) and stamina >= 380 and
                now >= self.cooldown and now-self.last_plant >= 4.8 and
                self.last_window != self.since):
            if self.bearing:
                dx, dz, view = self.bearing
                stick, _ = steer(*self.forecast(dx, dz, 0), view)
            self.last_window = self.since
            self.events.append([round(now, 3), "target window", reason, round(distance)])
            if priority or (self.art_key(now, distance) and distance <= 1170 and self.stationary(now)):
                return super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
            self.used = self.since
            self.stopped_at = -100.
            self.armed_at = now
            self.cooldown = now+.95
            return .72, (stick+" 13", START)
        self.priority = None
        if self.quest == 1002 and self.motion in ((2, 7), (2, 8)):
            return .14, (lateral(stick)+" 10",)
        if distance > 1380:
            return .18, (stick+" 12",)
        if distance < 720 or abs(height) > 145 or (
                self.motion[0] == 7 and self.motion[1] in RUSH[self.quest] and not self.stationary(now)):
            return .17, (lateral(stick)+" 12",)
        return .10, ()
