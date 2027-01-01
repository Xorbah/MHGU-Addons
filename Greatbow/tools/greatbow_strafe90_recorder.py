"""Add the strafe input policy to the pinned Evade108 hunt loop."""
from hashlib import sha256
from pathlib import Path

from greatbow_evade108_recorder import CONTROLLER as EVADE, RECORDER as BASE

CONTROLLER = "dd560087ea5ae91355b41ca48ffa79c3633d661520a4c3e8bc888328ebd89a9a"
RECORDER = "beb796d5b9b59aaa44f3bfda52ff51d6873a2e721d06cd1ca6b8db19c9f26da7"


def instrument(script):
    if sha256(script).hexdigest() != BASE:
        raise ValueError("Unexpected Evade108 recorder")
    text = script.decode().replace(" from greatbow_evade108 import EvadeHunter",
                                   " from greatbow_strafe90 import StrafeHunter")
    text = text.replace(" planner=EvadeHunter(q)", """ planner=StrafeHunter(q)
 r['strafe90_hash']=hashlib.sha256((policy.parent/'greatbow_strafe90.py').read_bytes()).hexdigest()
 r['strafes']=planner.strafes""")
    compile(text, "strafe90.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected strafe recorder")
    return data


def strafe90_recorder(folder, source):
    for name, digest in (("evade108", EVADE), ("strafe90", CONTROLLER)):
        if sha256(Path(__file__).with_name(f"greatbow_{name}.py").read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected Diablos controller")
    path = Path(folder) / "strafe90.py"
    data = instrument(source.read_bytes())
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected Diablos strafe recorder")
    return path
