"""Diablos range and joint prediction experiment. Emits ordinary Guild inputs."""
from math import atan2, degrees, hypot

from greatbow_cue import START
from greatbow_diablos import RECOVERIES
from greatbow_exit import ExitHunter, TAIL, WINGS, offset_stick, select_target
from greatbow_field_tactics import STICKS, delta, pivot, steer
from greatbow_high_rank import lead_vector
from greatbow_punish import READY
from greatbow_sight import obstruction


def expected_shift(motion, origin, points):
    # Modest forward travel after a rush or emergence. Leave extra room
    # after a double swing. Never extrapolate instantaneous speed for 4.8 s.
    advance = {(7, 4): 175, (7, 15): 260, (7, 2): -240}.get(motion, 0)
    head = points.get(103)
    if head and advance:
        x, z = head[0]-origin[0], head[2]-origin[2]
        length = hypot(x, z)
        if length >= 100:
            return x*advance/length, z*advance/length
    return 0., 0.


def project_joints(samples, tick, distance):
    """Lead local joint movement separately from whole-monster translation."""
    now, root, points = samples[-1]
    if len(samples) < 3 or tick < 72:
        return points, {}
    first = samples[0]
    middle = min(samples, key=lambda s: abs(s[0]-(first[0]+now)/2))
    span = now-first[0]
    if not .12 <= span <= .35 or min(now-middle[0], middle[0]-first[0]) < .035:
        return points, {}
    horizon = min(.36, max(0, 120-tick)/30 + distance/4250)
    result, shifts = dict(points), {}
    for bone, point in points.items():
        if bone not in first[2] or bone not in middle[2]:
            continue
        offsets = [(p[bone][0]-o[0], p[bone][2]-o[2]) for _, o, p in (first, middle, samples[-1])]
        (x, z), (u, v), (a, b) = offsets
        left, right = hypot(u-x, v-z), hypot(a-u, b-v)
        travel = hypot(a-x, b-z)
        if (min(left, right) < 2 or (u-x)*(a-u)+(v-z)*(b-v) < .75*left*right
                or not 35 <= travel/span <= 950):
            continue
        scale = min(horizon/span, 105/travel, .12*distance/travel)
        dx, dz = (a-x)*scale, (b-z)*scale
        result[bone] = (point[0]+dx, point[1], point[2]+dz)
        shifts[bone] = (round(dx), round(dz))
    return result, shifts


def candidate(dx, dz, origin, height, points, previous, yaw=None, tick=0):
    """Prefer exposed shaft or wing, with torso overlap when both are masked."""
    hunter = origin[0]-dx, height, origin[2]-dz
    best = None
    for bone in (*TAIL, *WINGS, 1):
        if bone not in points:
            continue
        pick = select_target(dx, dz, height, {bone: points[bone]}, origin, previous)
        if not pick:
            continue
        _, x, z = pick
        block = obstruction(hunter, points[bone], bone, points)
        if block is not None and (bone != 1 or block not in (2, 3)):
            continue
        scale = .9 if bone in TAIL else .8
        tx, tz = dx+x*scale, dz+z*scale
        error = 0 if yaw is None else abs(delta(degrees(atan2(tx, tz))-yaw*360/65536))
        if error > min(48, max(0, 120-tick)*.5 + 6):
            continue
        score = (60 if bone in TAIL else 45 if bone in WINGS else 40)
        score += (5 if previous == bone else 0) - .5*error
        if best is None or score > best[0]:
            best = score, bone, tx, tz
    return best[1:] if best else None


class RangeHunter(ExitHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.samples = []
        self.plans = []
        self.forecasts = []
        self.bearing = self.adjusted = None

    def observe(self, now, motion, mx, mz, present=True):
        reset = not present or not self.history or now-self.history[-1][0] > .45
        if reset or self.motion != motion:
            self.samples.clear()
            self.bearing = None
        if reset:
            self.adjusted = None
        super().observe(now, motion, mx, mz, present)

    def preparing(self, now):
        if not self.recovery or self.recovery == self.spent or self.below:
            return False
        motion, since = self.recovery
        early, late, _, _ = RECOVERIES[motion[1]]
        return early-1.05 <= now-since <= late

    def pose(self, origin, hunter_y, points):
        super().pose(origin, hunter_y, points)
        if self.history:
            now = self.history[-1][0]
            self.samples = [s for s in self.samples if 0 < now-s[0] <= .28]
            self.samples.append((now, origin, points))

    def face(self, dx, dz, camera):
        self.bearing = (dx, dz, camera)

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        ready = (self.bearing and self.preparing(now) and self.samples and
                 now-self.samples[-1][0] <= .1 and self.points and action in READY and drawn
                 and slot == 0 and hp >= 35 and stamina >= 380 and abs(height) <= 145
                 and now >= self.cooldown and now >= self.exit_until)
        if ready:
            dx, dz, camera = self.bearing
            sx, sz = expected_shift(self.motion, self.origin, self.points)
            x, z = dx+sx, dz+sz
            expected = hypot(x, z)
            early, late, near, far = RECOVERIES[self.recovery[0][1]]
            age = now-self.recovery[1]
            choice = candidate(x, z, self.origin, self.hunter_y, self.points, None)
            if (self.adjusted != self.recovery and self.motion == self.recovery[0]
                    and age < late-.42 and not self.danger(now) and distance > 200
                    and (age < early or expected < 780 or distance < near)):
                # Move before the opening. Back out diagonally at close range,
                # close a long gap or seek a clearer broadside at middle range.
                head = self.points.get(103, self.origin)
                cross = (head[0]-self.origin[0])*dz - (head[2]-self.origin[2])*dx
                side = (-1 if cross > 0 else 1) if abs(cross) > 40*distance else self.side
                step = (3 if expected < 990 or distance < near+90 else
                        0 if distance > far+200 else 1 if expected > 1550 else
                        2 if not choice or choice[0] == 1 else None)
                if step is not None:
                    self.adjusted = self.recovery
                    direction = offset_stick(stick, side*step)
                    self.events.append([round(now, 3), "range input", self.motion,
                                        round(distance), round(expected), step, direction])
                    return .24, (direction+" 14",)
        wait, commands = super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
        if ready and commands and commands[-1] == START:
            tx, tz = (choice[1], choice[2]) if choice else (x, z)
            # Bias the initial facing toward the predicted line only when the
            # current center will remain comfortably inside the pivot arc.
            direction, _ = steer(tx, tz, camera)
            heading = camera + 45*STICKS.index(direction[6:])
            if direction != stick and abs(delta(degrees(atan2(dx, dz))-heading)) <= 29:
                commands = (direction+" 13", START)
            self.plans.append([round(now, 3), self.motion, round(distance), round(expected),
                               choice[0] if choice else None, commands[0] != stick+" 13"])
        return wait, commands

    def aim(self, dx, dz, yaw, tick):
        if self.below or not self.motion or not self.history:
            return ()
        x, z = lead_vector(dx, dz, self.history, self.since, tick)
        self.leads += (x, z) != (dx, dz)
        points, shifts = project_joints(self.samples, tick, hypot(dx, dz)) if self.samples else ({}, {})
        choice = candidate(x, z, self.origin, self.hunter_y, points, self.target, yaw, tick)
        self.target = None
        if choice:
            self.target, x, z = choice
        self.aim_log.append([self.last_draw, tick, self.target, round(x-dx), round(z-dz)])
        self.forecasts.append([self.last_draw, tick, self.target, shifts.get(self.target),
                               round(self.history[-1][0], 3)])
        return pivot(x, z, yaw)
