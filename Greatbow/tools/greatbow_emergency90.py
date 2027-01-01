"""Exercise a voluntary mid-draw R release on alternate Guild shots."""
from hashlib import sha256

from greatbow_field90_recorder import RECORDER as BASE


def instrument(source):
    if sha256(source).hexdigest() != BASE:
        raise ValueError("Unexpected 90-tick field recorder")
    text = source.decode().replace(" r['strafes']=planner.strafes",
                                   " r['emergencies']=[]\n r['strafes']=planner.strafes")
    # Stop renewing R only on ordinary draws armed by the controller.
    # Previous input pulses expire naturally. Count the actual motion at
    # launch separately since the hunter may be interrupted in between.
    return text.replace("   renewal=planner.hold", """   if (ph==2 and tick>=39 and act==(16,2) and hp and a and a==b and
       cnt[1]%2==0 and planner.active_draw==cnt[0]):
    r['emergencies'].append([round(now,3),cnt[0],tick])
    planner.active_draw=None
   renewal=planner.hold""").encode()
