"""Derive the tempo test from the pinned Range recording loop."""
from hashlib import sha256
from pathlib import Path

from greatbow_range_recorder import CONTROLLER as RANGE, RECORDER as BASE

CONTROLLER = "fba173df7a5bfb415170765dd46bf09aa82b6872f0b7d879d2914ffac5e53866"
RECORDER = "428539e10e2501629bf1b4ee83ac3675ee9ddc574d4ecce8602074cb8fd22bac"


def instrument(script):
    if sha256(script).hexdigest() != BASE:
        raise ValueError("Unexpected Range recorder")
    text = script.decode().replace(" from greatbow_range import RangeHunter",
                                  " from greatbow_tempo import TempoHunter")
    text = text.replace(" planner=RangeHunter(q)", """ planner=TempoHunter(q)
 r['tempo_hash']=hashlib.sha256((policy.parent/'greatbow_tempo.py').read_bytes()).hexdigest()
 r['spacing']=planner.spacing""")
    compile(text, "tempo.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected tempo recorder")
    return data


def tempo_recorder(folder, source):
    for name, digest in (("tempo", CONTROLLER), ("range", RANGE)):
        if sha256(Path(__file__).with_name(f"greatbow_{name}.py").read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected Diablos controller")
    path = Path(folder) / "tempo.py"
    data = instrument(source.read_bytes())
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected Diablos tempo recorder")
    return path
