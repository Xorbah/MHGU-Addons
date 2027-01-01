"""Pin the 108-tick input trial to the unchanged Escape hunt loop."""
from hashlib import sha256
from pathlib import Path

from greatbow_escape_recorder import CONTROLLER as ESCAPE, RECORDER as BASE

CONTROLLER = "3998e3268832334a05b08341a4cff26fa1079d19247ed50ebaebd6ff0c28766f"
RECORDER = "3e314c72345a3304e0ee45d7373aad1b9e41913420598ab30ae1d76fd977f3ae"


def instrument(script):
    if sha256(script).hexdigest() != BASE:
        raise ValueError("Unexpected Escape recorder")
    text = script.decode().replace(" from greatbow_escape import EscapeHunter",
                                   " from greatbow_release108 import ReleaseHunter")
    text = text.replace(" planner=EscapeHunter(q)", """ planner=ReleaseHunter(q)
 r['release108_hash']=hashlib.sha256((policy.parent/'greatbow_release108.py').read_bytes()).hexdigest()
 r['renewals']=planner.renewals""")
    compile(text, "release108.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected release timing recorder")
    return data


def release108_recorder(folder, source):
    for name, digest in (("escape", ESCAPE), ("release108", CONTROLLER)):
        if sha256(Path(__file__).with_name(f"greatbow_{name}.py").read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected Diablos controller")
    path = Path(folder) / "release108.py"
    data = instrument(source.read_bytes())
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected Diablos release timing recorder")
    return path
