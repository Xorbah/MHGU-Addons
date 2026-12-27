"""Read only the isolated trial processes started by local_pair.py."""
from local_pair import study, work, party_size
from pathlib import Path
import ctypes as c
import json, time, re, struct, sys
k=c.WinDLL("kernel32",use_last_error=True)
P=c.c_void_p
k.OpenProcess.restype=P
class Peer:
    def __init__(self,i):
        self.i=i
        self.root=study/f'p{i}'
        self.pid=int((self.root/'test-pid.txt').read_text())
        self.handle=P(k.OpenProcess(0x410,False,self.pid))
        buf=c.create_unicode_buffer(32768)
        n=c.c_uint32(len(buf))
        assert k.QueryFullProcessImageNameW(self.handle,0,buf,c.byref(n))
        assert Path(buf.value).resolve()==(work/f'field-finals/lane{i-1}/mhgurecomp.exe').resolve()
        log=(self.root/'log.txt').read_text(errors='replace')
        assert 'loaded subsdk3 at 02fd5000 size 0002b000' in log
        assert 'GreatbowFeedback: loaded' in log
        self.symbols=json.loads((work/'brace-windows/symbols.json').read_text(encoding='utf-8-sig'))
        self.base=0x02fd5000
    def alive(self):
        exitcode=c.c_uint32()
        return k.GetExitCodeProcess(self.handle,c.byref(exitcode)) and exitcode.value==259
    def read(self,a,fmt='I'):
        b=c.create_string_buffer(struct.calcsize('<'+fmt))
        if a<0x200000 or a>=0xf0000000 or not k.ReadProcessMemory(self.handle,P(0x10000000000+a),b,len(b),None):
            return (0,)*len(struct.unpack('<'+fmt,b.raw))
        return struct.unpack('<'+fmt,b.raw)
    def u(self,a):
        return self.read(a)[0]
    def get(self,name,fmt='I'):
        return self.read(self.base+self.symbols[name],fmt)
    def send(self,*cmd):
        with (self.root/'input.txt').open('a',encoding='ascii') as f:
            print(*cmd,sep='\n',file=f)
    def ring(self,slot):
        s=self.base+self.symbols['hunters']+396*slot
        count=self.u(s+92)
        entries=[self.read(s+120+16*n,'4I') for n in range(4)]
        if count != self.u(s+92) or not self.alive():
            raise RuntimeError("Capture both projectile buffers between shots")
        return count,entries
    def sample(self):
        u=self.u;read=self.read
        mgr=u(0x1a85b58);gc=u(0x1a8ca48)
        out=dict(slot=u(gc+48) if gc else -1,players={},enemies={})
        if not mgr:return out
        for j,actor in enumerate(read(mgr+28,'4I')):
            info=u(actor+0x13c4)
            if not actor or not info:continue
            s=self.base+self.symbols['hunters']+396*j
            owner,phase,tick=read(s,'3I')
            item=dict(gear=read(info+28,'HH'),area=read(actor+0x1054,'B')[0],
                pos=read(actor+64,'3f'),yaw=read(actor+0xfec,'H')[0],act=read(actor+0x2506,'H2xH'),
                hp=read(actor+0x13d6,'H')[0],drawn=u(actor+0x114c),
                bound=actor==owner,phase=phase,tick=tick,anchor=read(s+24,'3f'),
                grip=u(s+56),shots=u(s+92),launched=u(s+100),motion=u(s+108),
                dust=u(s+184),string=u(s+188),wake=u(s+192),brace=u(s+208))
            if item['shots']:
                shell,motion,recovery,distill=read(s+120+16*((item['shots']-1)%4),'4I')
                item['shell']=shell
                if u(s+92)==item['shots'] and shell:
                    item['shot_power']=(motion,recovery,distill)
                item['arrow']=read(shell+64,'3f')
            out['players'][j]=item
        out['counts']=self.get('gb_draws','4I')
        out['cues']=self.get('gb_cues','7I')
        out['power']=self.get('gb_last_power')[0]
        out['ammo']=self.get('gb_ammo','2I')
        em=u(0x1a51fe0)
        if em:
            for j,e in enumerate(read(em+28,'10I')):
                if not e:continue
                x=u(e+0x1428)
                if x and not read(e+0xb5f7,'B')[0]:
                    out['enemies'][j]=dict(id=read(e+0xb5f4,'H')[0],hp=u(x+0x370),area=read(e+0x1054,'B')[0],
                        pos=read(e+64,'3f'),act=read(e+0x73e0,'BB'))
        cam=u(u(0x2326504)+0x54)
        if cam:out['camera']=[read(cam+64,'3f'),read(cam+96,'3f')]
        return out

def record(remaining=False):
    if remaining:
        assert party_size in (3,4) and (study/'pair.jsonl').exists()
        assert any(line.endswith(f' {party_size} cut') for line in (study/'relay.log').read_text().splitlines())
        assert '[exit] code 0' in (study/f'p{party_size}'/'log.txt').read_text(errors='replace')
    peers=[Peer(i) for i in range(1,party_size if remaining else party_size+1)]
    seen=set()
    start=time.monotonic()
    with (study/('remaining.jsonl' if remaining else 'pair.jsonl')).open('x') as f:
        while all(p.alive() for p in peers) and not (study/'stop-recording').exists():
            now=time.monotonic()
            if now-start>3600:break
            both=[p.sample() for p in peers]
            busy=False
            for idx,r in enumerate(both):
                a=r['players'].get(r['slot'])
                if not a or not a['bound'] or a['phase'] not in (1,2,3,4):continue
                busy=True
                tag='ready' if a['phase']==3 else 'fired' if a['phase']==4 and a['launched'] else 'draw' if a['phase']==2 and a['tick']>=70 else ''
                if not tag:continue
                name=('remaining-' if remaining else '')+f"p{idx+1}-{r['counts'][0]}-{tag}"
                if name not in seen and len(seen)<48:
                    seen.add(name)
                    for p in peers:p.send('shot '+name)
            print(json.dumps([round(now,4),*both],separators=(',',':')),file=f,flush=True)
            time.sleep(.027 if busy else .14)
def snapshot_ring():
    peers=[Peer(i) for i in range(1,party_size+1)]
    data=dict(timestamp=time.monotonic(),
              peers=[[p.ring(j) for j in range(party_size)] for p in peers])
    with (study/'combat-ring.json').open('x') as f:
        json.dump(data,f)

if __name__=='__main__':
    if sys.argv[1:]==['--ring']:
        snapshot_ring()
    elif sys.argv[1:]==['--remaining']:
        record(remaining=True)
    else:
        record()
