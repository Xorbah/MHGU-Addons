"""Diablos Guild test policy for pre-plant risk and visible shot lanes."""
from math import atan2, degrees, hypot, isfinite
from struct import unpack_from

from greatbow_exit import ExitHunter, TAIL, WINGS, offset_stick
from greatbow_field_tactics import delta, pivot
from greatbow_high_rank import lead_vector
from greatbow_punish import READY

# Contact groups from em007_00. Use world poses and conservative approximate
# radii in game units. These tests do not simulate the game's hit resolution.
LEGS = ((15, 17, 80), (19, 21, 90))
BLOCKERS = {1: 142, 2: 168, 3: 100, 101: 105, 103: 122, 145: 92,
            15: 98, 17: 74, 80: 78, 19: 98, 21: 74, 90: 78}
BONES = tuple(BLOCKERS) + TAIL + WINGS


def joint_positions(count, ids, poses, origin):
    if not 0 < count <= 255 or len(ids) < 146 or len(poses) < count * 160:
        return {}
    points = {}
    for bone in BONES:
        index = ids[bone]
        if index >= count:
            continue
        point = unpack_from("<3f", poses, 160 * index + 64)
        if all(isfinite(v) for v in point) and sum((x-y)**2 for x, y in zip(point, origin)) < 1350**2:
            points[bone] = point
    return points


def blockers(points):
    for bone, radius in BLOCKERS.items():
        if bone in points:
            yield bone, points[bone], radius
    for leg in LEGS:
        for a, b in zip(leg, leg[1:]):
            if a in points and b in points:
                yield a, tuple((u+v)/2 for u, v in zip(points[a], points[b])), 83


def obstruction(hunter, point, bone, points):
    """Reject a nearer silhouette crossing the estimated fixed-height flight."""
    x, y, z = hunter
    dx, dz = point[0]-x, point[2]-z
    gap = hypot(dx, dz)
    if gap < 1:
        return "near"
    for other, (ox, oy, oz), radius in blockers(points):
        if other == bone:
            continue
        forward = ((ox-x)*dx + (oz-z)*dz)/gap
        if not 0 < forward < gap-35:
            continue
        lateral = ((ox-x)*dz - (oz-z)*dx)/gap
        vertical = oy-y-(160 + .035*forward)
        if lateral*lateral + vertical*vertical < radius*radius:
            return other
    return None


def visible_target(hunter, origin, points, previous=None):
    dx, dz = origin[0]-hunter[0], origin[2]-hunter[2]
    distance = hypot(dx, dz)
    blocked = {}
    best = None
    if not 420 <= distance <= 2850:
        return None, blocked
    for bone in (*TAIL, *WINGS, 1):
        if bone not in points:
            continue
        point = points[bone]
        x, z = point[0]-hunter[0], point[2]-hunter[2]
        gap = hypot(x, z)
        if gap < 300 or x*dx+z*dz <= 0 or abs(x*dz-z*dx) > .42*distance*gap:
            continue
        vertical = abs(point[1]-hunter[1]-160-.035*gap)
        if vertical > (130 if bone in TAIL else 205):
            continue
        block = obstruction(hunter, point, bone, points)
        if block is not None:
            blocked[bone] = block
            continue
        score = (60 if bone in TAIL else 45 if bone in WINGS else 40)
        score += (5 if bone == previous else 0) - .045*vertical - .012*(gap-distance)
        if best is None or score > best[0]:
            best = (score, bone, x, z)
    return (best[1:] if best else None), blocked


class SightHunter(ExitHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.rush_chain = self.skipped = self.shifted = None
        self.bearing = None
        self.lanes = []

    def observe(self, now, motion, mx, mz, present=True):
        previous = self.motion
        gap = not self.history or now-self.history[-1][0] > .45
        super().observe(now, motion, mx, mz, present)
        if not present or gap:
            self.rush_chain = self.skipped = self.shifted = self.bearing = None
        elif motion != previous and motion == (7, 8):
            self.rush_chain = self.recovery if previous == (2, 7) else None

    def face(self, dx, dz, camera):
        self.bearing = (dx, dz)

    def risky(self, now):
        return bool(self.recovery and self.rush_chain == self.recovery and
                    now - self.recovery[1] >= 3.4)

    def prioritize(self, now, *args, **kwargs):
        return not self.risky(now) and super().prioritize(now, *args, **kwargs)

    def lane(self, dx, dz, tick):
        hunter = self.origin[0]-dx, self.hunter_y, self.origin[2]-dz
        choice, blocked = visible_target(hunter, self.origin, self.points, self.target)
        self.lanes.append([round(self.history[-1][0], 3), tick,
                           choice[0] if choice else None, list(blocked.items())])
        return choice, blocked

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        bounds = self.window(now)
        if (bounds and hp >= 35 and drawn and action in READY and slot == 0 and
                stamina >= 380 and abs(height) <= 145 and now >= self.cooldown and
                bounds[0] <= distance <= bounds[1]):
            if self.risky(now):
                if self.skipped != self.recovery:
                    self.skipped = self.recovery
                    self.events.append([round(now, 3), "burrow risk", round(distance)])
                # Defer only this late recovery. Keep the next attack eligible.
                return .15, (offset_stick(stick, 2*self.side)+" 10",)
            if self.bearing and self.points:
                choice, blocked = self.lane(*self.bearing, -1)
                if (not choice and blocked and self.shifted != self.recovery and
                        self.motion == self.recovery[0] and not self.danger(now)):
                    self.shifted = self.recovery
                    self.events.append([round(now, 3), "seek lane", round(distance)])
                    return .18, (offset_stick(stick, 2*self.side)+" 11",)
        return super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)

    def aim(self, dx, dz, yaw, tick):
        if self.below or not self.motion:
            return ()
        x, z = lead_vector(dx, dz, self.history, self.since, tick)
        self.leads += (x, z) != (dx, dz)
        choice, _ = self.lane(dx, dz, tick)
        self.target = None
        if choice:
            bone, tx, tz = choice
            tx, tz = tx+x-dx, tz+z-dz
            if abs(delta(degrees(atan2(tx, tz))-yaw*360/65536)) <= 50:
                self.target = bone
                x, z = tx, tz
        self.aim_log.append([self.last_draw, tick, self.target, round(x-dx), round(z-dz)])
        return pivot(x, z, yaw)
