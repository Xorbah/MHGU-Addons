"""Diablos test hunter. Only emits controller inputs in the isolated Guild harness."""
from math import atan2, degrees, hypot, isfinite

from greatbow_diablos import DiablosHunter, RUSHES
from greatbow_field_tactics import STICKS, delta, pivot
from greatbow_high_rank import lead_vector
from greatbow_punish import READY

# em007_00 body contacts. The end club (145) resists shot damage.
BONES = (1, 8, 12, 103, 141, 142, 144)
WINGS = (8, 12)
TAIL = (141, 142, 144)


def joint_positions(count, ids, poses, origin):
    """Use GU's bone ID remap and the translations in the posed world matrices."""
    if not 0 < count <= 255 or len(ids) < 145 or len(poses) < count * 160:
        return {}
    import struct
    points = {}
    for bone in BONES:
        index = ids[bone]
        if index >= count:
            continue
        point = struct.unpack_from("<3f", poses, 160 * index + 64)
        if all(isfinite(v) for v in point) and sum((x-y)**2 for x, y in zip(point, origin)) < 1350**2:
            points[bone] = point
    return points


def select_target(dx, dz, hunter_y, points, origin, previous=None):
    """Prefer exposed tail shaft, then near wing, with a central fallback.

    A fixed-height arrow cannot be steered vertically. Reject occluded joints
    behind the torso and limit lateral corrections to a fraction of the arc.
    """
    dist = hypot(dx, dz)
    if not 420 <= dist <= 2850:
        return None
    best = None
    for bone in (*TAIL, *WINGS, 1):
        if bone not in points:
            continue
        x, y, z = points[bone]
        x, z = x-origin[0], z-origin[2]
        across = (x*dz-z*dx)/dist
        behind = (x*dx+z*dz)/dist
        if behind > 80 and abs(across) < 225 or behind > 220:
            continue
        gap = dist+behind
        if gap < 300 or abs(across) > .39*gap:
            continue
        vertical = abs(y - hunter_y - (160 + .035*gap))
        if vertical > (130 if bone in TAIL else 205):
            continue
        score = (60 if bone in TAIL else 45 if bone in WINGS else 40)
        score += (6 if bone == previous else 0) - .045*vertical - .012*behind
        if bone in WINGS and abs(across) < 90:
            score -= 10
        if best is None or score > best[0]:
            best = score, bone, x, z
    return best[1:] if best else None


def offset_stick(stick, steps):
    return "STICK_" + STICKS[(STICKS.index(stick[6:]) + steps) % 8]


class ExitHunter(DiablosHunter):
    def __init__(self, quest):
        super().__init__(quest)
        self.points = {}
        self.target = self.recoil = self.dodged = None
        self.exit_until = -1.
        self.side = 1
        self.aim_log = []
        self.origin = (0, 0, 0)
        self.hunter_y = 0

    def pose(self, origin, hunter_y, points):
        self.origin, self.hunter_y, self.points = origin, hunter_y, points

    def observe(self, now, motion, mx, mz, present=True):
        if not present or (self.history and now - self.history[-1][0] > .45):
            self.exit_until = -1.
            self.points = {}
            self.target = None
        super().observe(now, motion, mx, mz, present)

    def aim(self, dx, dz, yaw, tick):
        if self.below or not self.motion:
            return ()
        x, z = lead_vector(dx, dz, self.history, self.since, tick)
        self.leads += (x, z) != (dx, dz)
        choice = select_target(dx, dz, self.hunter_y, self.points, self.origin, self.target)
        self.target = None
        if choice:
            bone, ax, az = choice
            # Retain some torso overlap on fast turns and at long range.
            scale = .85 if bone in TAIL else .78
            tx, tz = x + ax*scale, z + az*scale
            if abs(delta(degrees(atan2(tx, tz))-yaw*360/65536)) <= 50:
                self.target = bone
                x, z = tx, tz
        self.aim_log.append([self.last_draw, tick, self.target, round(x-dx), round(z-dz)])
        return pivot(x, z, yaw)

    def after_shot(self, now, phase, tick, shots, action, distance, stamina, dx, dz):
        if phase in (1, 2, 3):
            self.exit_until = -1.
            if phase == 1:
                self.target = None
            return ()
        if (phase != 4 or not shots or shots == self.recoil or not self.motion
                or action not in ((16, 0), (16, 1)) or not 1 <= tick <= 14):
            return ()
        self.recoil = shots
        self.exit_until = now + 2.35
        # Step to the flank that moves us away from the head and toward the tail.
        head = self.points.get(103)
        if head:
            side = (head[0]-self.origin[0])*dz - (head[2]-self.origin[2])*dx
            if abs(side) > 40 * distance:
                self.side = -1 if side > 0 else 1
        if stamina >= 170 and (self.motion in RUSHES or distance < 1000 or
                               self.danger(now) or self.below):
            self.events.append([round(now, 3), "step input", shots, tick, self.motion])
            return ("B 5",)
        return ()

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        if (now < self.exit_until and self.motion and action in READY and drawn and hp
                and not self.window(now)):
            rush = self.motion in RUSHES or self.motion in ((2, 7), (2, 8))
            danger = rush or self.danger(now) or self.below
            if danger or distance < 820:
                direction = offset_stick(stick, self.side * (2 if danger else 3))
                if (danger and distance < 1450 and self.dodged != self.recoil and
                        stamina >= 240 and now-self.last_roll > 1.25):
                    self.dodged = self.recoil
                    self.last_roll = self.last_side = now
                    self.events.append([round(now, 3), "exit roll", self.recoil, direction])
                    return .63, (direction+" 19", "B 6 2")
                self.events.append([round(now, 3), "flank", self.recoil, direction])
                return .16, (direction+" 10",)
            if distance > 1480:
                return .16, (offset_stick(stick, self.side)+" 10",)
        return super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
