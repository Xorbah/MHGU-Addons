"""Add a post-release input poll to the pinned Tempo recorder."""
from hashlib import sha256
from pathlib import Path

from greatbow_tempo_recorder import CONTROLLER as TEMPO, RECORDER as BASE

CONTROLLER = "47b8f6f2dabae8f330720bffc376ca6524d7fa2d2d6835f4f465bbf1710f4574"
RECORDER = "8a08aa7fc906f2c38a06e49fcf8a8b5856a39edda4ea8a4e27b93cefbad457b2"


def instrument(script):
    if sha256(script).hexdigest() != BASE:
        raise ValueError("Unexpected Tempo recorder")
    text = script.decode().replace(" from greatbow_tempo import TempoHunter",
                                   " from greatbow_escape import EscapeHunter")
    text = text.replace(" planner=TempoHunter(q)", """ planner=EscapeHunter(q)
 r['escape_hash']=hashlib.sha256((policy.parent/'greatbow_escape.py').read_bytes()).hexdigest()""")
    normal = "  if now>=due and not ph and act[0]<64:"
    text = text.replace(normal, """  if cue and a and a==b and hp and mhp:
   escape=planner.evade(now,ph,tick,cnt[1],act,st[0],view)
   if escape:
    wait,commands=escape;issue(*commands);due=now+wait
""" + normal)
    compile(text, "escape.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected Escape recorder")
    return data


def escape_recorder(folder, source):
    for name, digest in (("escape", CONTROLLER), ("tempo", TEMPO)):
        if sha256(Path(__file__).with_name(f"greatbow_{name}.py").read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected Diablos controller")
    path = Path(folder) / "escape.py"
    data = instrument(source.read_bytes())
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected Diablos escape recorder")
    return path
