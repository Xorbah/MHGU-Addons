"""Read the owner's and observers' actual Greatbow mesh and native shell.
Use with local_pair's disposable clients. No memory writes or controller input.
"""
import json
import math
import time
from pair_recorder import Peer, study, party_size


def heading(x,z):
    return math.degrees(math.atan2(x,z))


def sample(p,slot):
    read,u=p.read,p.u
    h=u(u(0x1a85b58)+28+4*slot)
    b=p.base+p.symbols['hunters']+396*slot
    if not h or u(b)!=h or u(u(h+0x13c4)+28)&31!=26:
        return
    phase,tick=read(b+4,'2I')
    count=u(b+92)
    row=dict(t=round(time.monotonic(),5),slot=slot,phase=phase,tick=tick,
             count=count,area=read(h+0x1054,'B')[0],pos=read(h+64,'3f'),
             yaw=read(h+0xfec,'H')[0]*360/65536,grip=u(b+56),launched=u(b+100))
    j=u(u(h+0x23a0)+0x494)
    if j and phase in (2,3,4):
        m=read(j+16,'16f')
        row.update(bow=heading(m[4],m[6]),contact=read(b+76,'3f'),
                   tip=[m[12+k]-108.38641*m[4+k]+8*m[8+k] for k in range(3)])
    if count:
        shell=u(b+120+16*((count-1)%4))
        if shell:
            vel=read(shell+0x1010,'3f')
            row.update(velocity=vel,flight=heading(vel[0],vel[2]),arrow=read(shell+64,'3f'))
    if count==u(b+92) and phase==u(b+4):
        return row


def record(peers,slots,path,stop):
    with path.open('x',buffering=1) as f:
        while not stop():
            for i,p in peers.items():
                for slot in slots:
                    row=sample(p,slot)
                    if row:
                        print(json.dumps(dict(client=i,**row),separators=(',',':')),file=f)
            time.sleep(.012)


if __name__=='__main__':
    record({i:Peer(i) for i in range(1,party_size+1)},range(4),study/'pivot-net.jsonl',
           lambda:(study/'stop-pivot').exists())
