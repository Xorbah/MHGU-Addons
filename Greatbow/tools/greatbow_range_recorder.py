"""Generate a range experiment from the verified Sight recording loop."""
from hashlib import sha256
from pathlib import Path

from greatbow_sight_recorder import CONTROLLER as SIGHT, RECORDER as BASE

CONTROLLER = "dfbb15a587cb194323b61766b28e7a2698de7ccda8cfed3d3e0a7cdceae888d2"
RECORDER = "f4223d523492154fa262bf66e982d8b7e4bffe57be6e66533f43aab3ef9a5d86"


def instrument(script):
    if sha256(script).hexdigest() != BASE:
        raise ValueError("Unexpected source recorder")
    text = script.decode().replace(" from greatbow_sight import SightHunter, joint_positions",
                                  " from greatbow_sight import joint_positions")
    text = text.replace(" planner=SightHunter(q)", """ from greatbow_range import RangeHunter
 planner=RangeHunter(q)
 r['range_hash']=hashlib.sha256((policy.parent/'greatbow_range.py').read_bytes()).hexdigest()
 r['plans']=planner.plans
 r['forecasts']=planner.forecasts""")
    text = text.replace(" r['lanes']=planner.lanes", "")
    text = text.replace("now>=due and planner.window(now)", "now>=due and planner.preparing(now)")
    compile(text, "range.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected range recorder")
    return data


def range_recorder(folder, source):
    for name, digest in (("range", CONTROLLER), ("sight", SIGHT)):
        if sha256(Path(__file__).with_name(f"greatbow_{name}.py").read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected Diablos controller")
    path = Path(folder) / "range.py"
    data = instrument(source.read_bytes())
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected Diablos range recorder")
    return path
