"""Derive the instrumented solo test loop from the pinned openings trial."""
from hashlib import sha256
from pathlib import Path

from audit_greatbow_openings import RECORDER as BASE


CONTROLLER = "290973caf15af94218c3aea86294b2c2dd5d62e041a2a75341b53fb52f518812"
RECORDER = "588ac39bd40a84c7808459e2ae2c796dd01974839e2018a10a1a887a3d535a3f"


def instrument(script):
    if sha256(script).hexdigest() != BASE:
        raise ValueError("Unexpected source recorder")
    text = script.decode()
    text = text.replace(" planner=DiablosHunter(q)", """ from greatbow_exit import ExitHunter, joint_positions
 planner=ExitHunter(q)
 r['exit_hash']=hashlib.sha256((policy.parent/'greatbow_exit.py').read_bytes()).hexdigest()
 r['aim_log']=planner.aim_log
 r['poses']=[]""")
    text = text.replace("   row.append(u(base+sym['gb_armored_hits']))",
                        """   row.append(u(base+sym['gb_armored_hits']))
   row.append(get(ei+0x488,'8h'))""")
    text = text.replace("  if cue:\n   renewal=", """  if cue and a and a==b and hp and mhp and ph in (1,2,3,4):
   count,joints,ids=get(m+0x490,'III')
   points={}
   if 0<count<=255 and joints and ids:
    points=joint_positions(count,read(g+ids,145),read(g+joints,count*160),(mx,my,mz))
   planner.pose((mx,my,mz),y,points)
   if not r['poses'] or now-r['poses'][-1][0]>.18:
    r['poses'].append([round(now,3),cnt[0],ph,count,[round(mx),round(my),round(mz)],{k:list(map(round,v)) for k,v in points.items()}])
   step=planner.after_shot(now,ph,tick,cnt[1],act,dist,st[0],mx-x,mz-z)
   if step:issue(*step)
  if cue:
   renewal=""")
    compile(text, "exit.py", "exec")
    data = text.encode()
    if sha256(data).hexdigest() != RECORDER:
        raise ValueError("Unexpected exit recorder")
    return data


def exit_recorder(folder, source):
    """Install the test-only loop alongside the verified opening controller."""
    if sha256(Path(__file__).with_name("greatbow_exit.py").read_bytes()).hexdigest() != CONTROLLER:
        raise ValueError("Unexpected exit controller")
    path = Path(folder) / "exit.py"
    data = instrument(source.read_bytes())
    if not path.exists():
        with path.open("xb") as out:
            out.write(data)
    if path.read_bytes() != data:
        raise ValueError("Unexpected exit recorder")
    return path


def part_observer(script):
    """Optional read-only sampler for the short pending part counters.

    Supply the same isolated hunter directory, weapon family and tag as the
    recorder. Only the pinned initialization up to the hunter lookup is used.
    """
    if sha256(script).hexdigest() != RECORDER:
        raise ValueError("Unexpected exit recorder")
    source = script.decode().split("r=dict(tag=", 1)[0]
    source += """assert get(m+0xb5f4,'H')[0]==7
last=None
with (out/(tag+'.parts')).open('x')as fp:
 while not (root/'done').exists() and not (out/(tag+'.json')).exists():
  data=read(g+ei+0x370,0x128)
  if len(data)<0x128:break
  hp=struct.unpack_from('<I',data)[0]
  part=struct.unpack_from('<8h',data,0x118)
  status=(u(base+sym['gb_releases']),u(base+sym['gb_contacts']),hp,part)
  if status!=last:
   print(json.dumps([round(time.monotonic(),4),*status]),file=fp,flush=True)
   last=status
  time.sleep(.004)
"""
    compile(source, "read_parts.py", "exec")
    return source.encode()
