"""Adapt the isolated Guild loop without using Diablos joints on other species."""
from hashlib import sha256
from pathlib import Path

from greatbow_strafe90_recorder import CONTROLLER as STRAFE, RECORDER as BASE

CONTROLLER = "9e299a89ae91c368ffbd24d53edfe773541779daefa8c0df07e14adb7c2b874b"
RECORDER = "cb9cd63b1defb486fb0b92119bb6e37985e266649fd2c0377b2a1b0dc16dffb7"


def instrument(script):
    if sha256(script).hexdigest() != BASE:
        raise ValueError("Unexpected strafe recorder")
    text = script.decode().replace("{807:1,1002:7,1006:23}.get(q,r['species'])",
                                   "{807:1,910:80,1006:23}[q]")
    start = text.index(" from greatbow_guild import guild_hunter")
    end = text.index(" r['guild_hash']", start)
    text = text[:start]+""" from greatbow_field90 import field_hunter
 planner=field_hunter(q)
 r['field90_hash']=hashlib.sha256((policy.parent/'greatbow_field90.py').read_bytes()).hexdigest()
 r['strafe90_hash']=hashlib.sha256((policy.parent/'greatbow_strafe90.py').read_bytes()).hexdigest()
 r['strafes']=planner.strafes
 r['renewals']=planner.renewals
"""+text[end:]
    start = text.index("  if cue and a and a==b and hp and mhp and (ph")
    end = text.index("  if cue:\n   renewal=", start)
    text = text[:start]+text[end:]
    start = text.index("   escape=planner.evade(")
    end = text.index("  if now>=due and not ph", start)
    text = text[:start]+"""   slide=planner.lateral_input(now,ph,tick,cnt[1],act,mx-x,mz-z)
   if slide:issue(*slide);due=now+.09
"""+text[end:]
    compile(text, "field90.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected field recorder")
    return data


def field_recorder(folder, source, *, bounded_pivot=False):
    for name, digest in (("strafe90", STRAFE), ("field90", CONTROLLER)):
        if sha256(Path(__file__).with_name(f"greatbow_{name}.py").read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected field controller")
    path = Path(folder) / "field90.py"
    data = instrument(source.read_bytes())
    if bounded_pivot:
        from greatbow_direction90 import POLICY, with_handoff
        if sha256(Path(__file__).with_name("greatbow_handoff90.py").read_bytes()).hexdigest() != POLICY:
            raise ValueError("Unexpected pivot policy")
        path = Path(folder)/"field90_bounded.py"
        data = with_handoff(data)
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected field recorder")
    return path
