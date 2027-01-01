"""Instrument only the controller and post-shot observation in the 108-tick loop."""
from hashlib import sha256
from pathlib import Path

from greatbow_release108_recorder import CONTROLLER as RELEASE, RECORDER as BASE

CONTROLLER = "873f454fc8f7ae6fb140a0ce058f2e8f5652973fc4820fca445fdefc5fff3ae8"
RECORDER = "95d9ab23b80a39b299938015a2f60c83e937e97e5d47cd6a857bf4948aa8ec66"


def instrument(script):
    if sha256(script).hexdigest() != BASE:
        raise ValueError("Unexpected Release108 recorder")
    text = script.decode().replace(" from greatbow_release108 import ReleaseHunter",
                                   " from greatbow_evade108 import EvadeHunter")
    text = text.replace(" planner=ReleaseHunter(q)", """ planner=EvadeHunter(q)
 r['evade108_hash']=hashlib.sha256((policy.parent/'greatbow_evade108.py').read_bytes()).hexdigest()
 r['defenses']=planner.defenses""")
    text = text.replace("planner.evade(now,ph,tick,cnt[1],act,st[0],view)",
                        "planner.evade(now,ph,tick,cnt[1],act,st[0],view,mx-x,mz-z)")
    compile(text, "evade108.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected evasion recorder")
    return data


def evade108_recorder(folder, source):
    for name, digest in (("release108", RELEASE), ("evade108", CONTROLLER)):
        if sha256(Path(__file__).with_name(f"greatbow_{name}.py").read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected Diablos controller")
    path = Path(folder) / "evade108.py"
    data = instrument(source.read_bytes())
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected Diablos evasion recorder")
    return path
