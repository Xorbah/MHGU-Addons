"""Threat-based R release for the isolated Guild hunter. No game state writes."""
from hashlib import sha256
from math import hypot

from greatbow_evade108 import approach
from greatbow_field90_recorder import RECORDER as BASE
from greatbow_punish import IMPACT
from greatbow_strafe90 import ticks_left

# Motion IDs with observed heavy reactions in the field recordings. These
# can break a planted draw during the last second. Other hits still cost HP.
HEAVY = {807: {4}, 1006: {5, 54, 55, 65, 70}, 910: {1, 6, 13, 15, 80, 82}}
# Longer reach seen in the previous camp-start runs. Default to close range.
REACH = {807: {2: 1700, 8: 1700}, 1006: {10: 2100, 61: 1900},
         910: {2: 1100, 6: 1450, 10: 1500, 13: 1900, 14: 1500, 34: 1950, 92: 1150, 93: 1550}}
# Approximate high-damage cutoff for the fixed test gear, including chip.
LOW_HP = {807: 60, 1006: 75, 910: 65}


def assess(quest, motion, age, marker, hp, distance, inward, across, height):
    """Return a reason and impact ETA or keep drawing. Times are in seconds."""
    if (quest not in HEAVY or not motion or motion[0] != 7 or age < 0 or hp <= 0
            or not 39 <= marker < 120 or abs(height) > 450):
        return None
    remaining = ticks_left(2, marker)/30
    move = motion[1]
    # Discard stale positions, implausible velocities and passing targets.
    if distance <= 0 or hypot(inward, across) > 4500:
        return None
    eta = IMPACT[quest].get(move)
    if (quest, move) == (1006, 54):
        eta = 2.45
    if eta is not None:
        eta -= age
    # A rush may arrive ahead of its usual hit frame. Only shorten the
    # estimate for an approach crossing the hunter's immediate vicinity.
    if inward >= 650 and abs(across) < .65*inward:
        intercept = (distance-450)/inward
        if 0 < intercept <= .85 and abs(across)*intercept < 400:
            eta = min(eta, intercept) if eta is not None and eta > 0 else intercept
    if eta is None or not .20 <= eta <= min(.95, remaining-.08):
        return None
    reach = REACH[quest].get(move, 900)
    if hypot(distance-inward*eta, across*eta) > reach:
        return None
    # Armor begins with 30 ticks remaining. Leave a small margin for
    # uncertainty in the sampled attack onset. It cannot prevent a faint.
    if move in HEAVY[quest]:
        return "heavy", eta
    if hp <= LOW_HP[quest]:
        return "low HP", eta
    if eta <= remaining-1+.12:
        return "before armor", eta
    return None


def consider(planner, now, phase, marker, draw, action, hp, present, dx, dz, height):
    """Stop renewing the current hold once. Never arm a draw or send a new R."""
    if (not present or not draw or draw != planner.active_draw or action != (16,2)
            or phase != 2 or marker < 39 or not planner.motion or not planner.history
            or now-planner.history[-1][0] > .10):
        return None
    inward, across = approach(planner.history, dx, dz)
    age = now-planner.since
    distance = hypot(dx, dz)
    decision = assess(planner.quest, planner.motion, age, marker, hp, distance, inward, across, height)
    if decision is None:
        return None
    reason, eta = decision
    planner.active_draw = None
    return dict(at=round(now,3), draw=draw, marker=marker, motion=planner.motion,
                age=age, distance=distance, inward=inward, across=across, height=height,
                hp=hp, reason=reason, eta=eta)


def instrument(source):
    """Add threat checks to the original pinned 90-tick field recorder."""
    if sha256(source).hexdigest() != BASE:
        raise ValueError("Unexpected 90-tick field recorder")
    text = source.decode().replace(" r['strafes']=planner.strafes", """ from greatbow_threat90 import consider
 r['threat_hash']=hashlib.sha256((policy.parent/'greatbow_threat90.py').read_bytes()).hexdigest()
 r['emergencies']=[]
 r['threats']=[]
 r['strafes']=planner.strafes""")
    return text.replace("   renewal=planner.hold", """   threat=consider(planner,now,ph,tick,cnt[0],act,hp,a and a==b and mhp,mx-x,mz-z,my-y)
   if threat:
    r['emergencies'].append([threat['at'],cnt[0],tick])
    r['threats'].append(threat)
   renewal=planner.hold""").encode()
