"""Instrument the isolated Rathian controller without changing the native weapon."""
from hashlib import sha256

from greatbow_field90_recorder import RECORDER as FIELD

# Fixed heading suppresses the test hunter's pivot inputs. Neither mode writes
# a yaw or a position. The last letter before the Guild digit sets the side.
RECORDER = "1c24d368a636baaabcd2d98e51ba524b25f994ff1b584f327cead14b5c944df5"
CASES = {"FixedL": 1, "FixedR": -1, "PivotL": 1, "PivotR": -1}


def instrument(source):
    if sha256(source).hexdigest() != FIELD:
        raise ValueError("Unexpected field recorder")
    script = source.decode()
    script = script.replace(" planner=field_hunter(q)", """ planner=field_hunter(q)
 case=tag.split('Cue')[-1].split('-')[0][:-1]
 assert q==807 and case in %r
 r['case']=case
 fixed=case.startswith('Fixed')
 side=1 if case.endswith('L') else -1""" % (tuple(CASES),))
    script = script.replace("if typ==26 and ph==2 and a==b", "if not fixed and typ==26 and ph==2 and a==b")
    script = script.replace("   slide=planner.lateral_input", """   if ph==4 and cnt[1]!=planner.last_strafe and 1<=tick<=14 and act in ((16,0),(16,1)):
    planner.last_strafe=cnt[1]
    planner.side=side
    planner.next_strafe=now
   slide=planner.lateral_input""")
    # Capture game stick angle, magnitude, root position and native shot rotation.
    # Skip torn observations that straddle a simulation tick or reaction.
    script = script.replace("  if key!=last or now>=diag:", """  if ph==4 and tick<=20:
   stick=get(p+0x140c,'3H')
   rotation=get(state+36,'4f')
   if (ph,tick)==get(state+4,'II') and act==get(p+0x2506,'H2xH'):
    r.setdefault('samples',[]).append([round(now,4),cnt[1],tick,act,stick[0],stick[2],(x,y,z),rotation,u(state+216)])
  if key!=last or now>=diag:""")
    script = script.replace("  time.sleep(.032)", "  time.sleep(.004 if ph==4 and tick<=20 else .032)")
    compile(script, "direction90.py", "exec")
    data = script.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected direction recorder")
    return data


HANDOFF = "4fddd53d02edd744f06fc45fba50ea4f57939d90f76411058d18584307056713"
POLICY = "422601242e8c02a2a08dd3c54d2b8ecfcace395127bc57d534cdf366026ce3d6"


def handoff(source):
    """Use the same observation code and tactics with shorter late pivot pulses."""
    data = with_handoff(instrument(source))
    if sha256(data).hexdigest() != HANDOFF:
        raise ValueError("Unexpected handoff recorder")
    return data


def with_handoff(source):
    """Also support ordinary field runs without forcing a strafe direction."""
    if sha256(source).hexdigest() not in (FIELD, RECORDER):
        raise ValueError("Unexpected source for pivot handoff")
    script = source.decode()
    script = script.replace(" planner=field_hunter(q)", """ from greatbow_handoff90 import release_pivot
 r['handoff_hash']=hashlib.sha256((policy.parent/'greatbow_handoff90.py').read_bytes()).hexdigest()
 planner=field_hunter(q)""")
    script = script.replace("   cmd=planner.aim(mx-x,mz-z,u(state+216),tick)",
                            "   cmd=release_pivot(planner.aim(mx-x,mz-z,u(state+216),tick),tick)")
    compile(script, "handoff90.py", "exec")
    return script.encode()
