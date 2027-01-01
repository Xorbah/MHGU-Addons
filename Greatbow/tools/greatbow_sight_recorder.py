"""Generate the sight trial from the verified exit test loop."""
from hashlib import sha256
from pathlib import Path

from greatbow_exit_recorder import RECORDER as EXIT

CONTROLLER = "5c56487ede3ffbdfaaf86527bda8414a67e416697cf32e385073d4cc0cf36c5a"
RECORDER = "3c45f8717764828c2fb3ae4ba1c8f14c3a46ba3299fb75917b575a629c782f05"


def instrument(script):
    if sha256(script).hexdigest() != EXIT:
        raise ValueError("Unexpected exit loop")
    text = script.decode().replace(" from greatbow_exit import ExitHunter, joint_positions",
                                  " from greatbow_sight import SightHunter, joint_positions")
    text = text.replace(" planner=ExitHunter(q)", """ planner=SightHunter(q)
 r['sight_hash']=hashlib.sha256((policy.parent/'greatbow_sight.py').read_bytes()).hexdigest()
 r['lanes']=planner.lanes""")
    text = text.replace("and mhp and ph in (1,2,3,4):",
                        "and mhp and (ph or (now>=due and planner.window(now))):")
    text = text.replace("read(g+ids,145)", "read(g+ids,146)")
    compile(text, "sight.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected sight loop")
    return data


def sight_recorder(folder, source):
    if sha256(Path(__file__).with_name("greatbow_sight.py").read_bytes()).hexdigest() != CONTROLLER:
        raise ValueError("Unexpected Diablos sight controller")
    path = Path(folder) / "sight.py"
    data = instrument(source.read_bytes())
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected Diablos sight recorder")
    return path
