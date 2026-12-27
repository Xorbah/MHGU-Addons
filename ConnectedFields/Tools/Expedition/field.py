"""Geometry and topology of the day and night Jurassic Frontier expedition."""
from pathlib import Path
from connections import Networks
import sys, struct, json, math, os
import numpy as np
from field_paths import LAB_ROOT as ROOT, DEV, GAME_ROOT, tool_dir
sys.path.insert(0,str(tool_dir()))
import arcpack,sdl,sis,sbc
GAME=GAME_ROOT/'data/romfs/nativeNX'

MAP=GAME/'loc/arc/stage/map_com/m01.arc'
def entries(path):return arcpack.read(path.read_bytes())[1]
import mod
from functools import lru_cache
@lru_cache(None)
def mapfiles():return entries(MAP)
def record(i,kind,tail=''):
    return next(b for n,t,b in mapfiles() if f'm01a{i:02}d' in n and t==kind and n.endswith(tail))
def info(i):return sis.parse(record(i,0x65375d5))
@lru_cache(None)
def surface(i,ext):
    s=sbc.parse(record(i,sbc.T_SBC,ext))
    vs=np.frombuffer(s['verts'],'<f4').reshape(-1,4)[:,:3]
    faces=np.frombuffer(s['tris'],'<u2').reshape(-1,16)[:,6:10]
    ix=faces[:,:3].astype(int)
    for part in s['parts']:
        _,_,t,n,v,_=part['pairs']
        ix[t:t+n]+=v
    return vs[ix].astype(float),faces[:,3],s['groups'],np.frombuffer(s['tris'],dtype='V32')
def height(i,x,z,guess):
    v,t,_,_=surface(i,'g00')
    a,b,c=v.transpose(1,0,2)
    u=b-a;w=c-a
    dx=x-a[:,0];dz=z-a[:,2]
    det=u[:,0]*w[:,2]-u[:,2]*w[:,0]
    div=np.where(abs(det)<1e-6,1,det)
    p=(w[:,2]*dx-w[:,0]*dz)/div;q=(u[:,0]*dz-u[:,2]*dx)/div
    valid=(p>=-1.e-5)&(q>=-1.e-5)&(p+q<=1.00001)&(det<-.1)
    y=(a[:,1]+u[:,1]*p+w[:,1]*q)[valid]
    if len(y)==0:return None
    return round(float(y[np.argmin(abs(y-guess))]),1)

HERE=Path(__file__).resolve().parent
LAB=ROOT/os.environ.get('FIELD_PROFILE','frontier')
DISPLAY_TRIALS={'echo-test':'Pool','glide-test':'First','soar-test':'Interrupted','crest-test':'Detour','ridge-test':'Late','gale-test':'Live','delta-test':'Delta','cove-test':'Third','cape-test':'Seventh','shoal-test':'Reef'}
AIR_TRIALS={'hop-test':'First','lift-test':'Timing','arcstep-test':'Local'}
assert LAB.parent==ROOT and LAB.name in ('frontier','qa2','qa3','day-review','frontier-night','pond-night','patrol-day','patrol-night','blend-day','blend-night','gravel-day','gravel-night','ledge-day','ledge-night','height-day','height-night',*AIR_TRIALS,*DISPLAY_TRIALS)
NIGHT=LAB.name in ('frontier-night','pond-night','patrol-night','blend-night','gravel-night','ledge-night','height-night',*AIR_TRIALS,*DISPLAY_TRIALS)
LIGHT='n' if NIGHT else 'd'
STAGE=GAME/('arc/stage/m01'+LIGHT)
QUESTS=(303,723,10106) if NIGHT else (201,206,10101)
REVIEW=HERE.parents[1]/'Review/Expedition'
if LAB.name=='pond-night':
    REVIEW=REVIEW/'Recovery'/'Pond'
elif LAB.name=='echo-test':
    REVIEW=REVIEW/'Recovery'/'Pool'
elif LAB.name=='shoal-test':
    REVIEW=REVIEW/'Settle'/'Reef'
elif LAB.name=='cape-test':
    REVIEW=REVIEW/'Landing'/'Seventh'
elif LAB.name=='cove-test':
    REVIEW=REVIEW/'Landing'/'Third'
elif LAB.name=='delta-test':
    REVIEW=REVIEW/'Landing'/'Live'
elif LAB.name in DISPLAY_TRIALS:
    REVIEW=REVIEW/'Glide'/DISPLAY_TRIALS[LAB.name]
elif LAB.name in AIR_TRIALS:
    REVIEW=REVIEW/'Airborne'/AIR_TRIALS[LAB.name]
elif LAB.name in ('height-day','height-night'):
    REVIEW=REVIEW/'Height'/('Night' if NIGHT else 'Day')
elif LAB.name in ('patrol-day','patrol-night'):
    REVIEW=REVIEW/'Night patrol'/('Night' if NIGHT else 'Day')
elif LAB.name in ('blend-day','blend-night'):
    REVIEW=REVIEW/'Follow-up'/('Night' if NIGHT else 'Day')
elif LAB.name in ('gravel-day','gravel-night'):
    REVIEW=REVIEW/'Refinement'/('Night' if NIGHT else 'Day')
elif LAB.name in ('ledge-day','ledge-night'):
    REVIEW=REVIEW/'Return'/('Night' if NIGHT else 'Day')
elif NIGHT:REVIEW=REVIEW/'Nightfall'
elif LAB.name=='day-review':REVIEW=REVIEW/'Nightfall/Day'
# Both lighting variants share m01d gameplay and collision entries in m01.arc.
def model_name(area):return f'm01a{area:02}{LIGHT}'
# The same materials occupy different mesh slots in the two Area 1 models.
TEMPLATES={13:63,22:43,24:46,56:38,60:49,62:51} if NIGHT else {i:i for i in (13,22,24,56,60,62)}
SKY=(82,83,84,85) if NIGHT else (15,)
OUT=LAB/'mods/Connected Frontier/romfs/nativeNX'
MOD,MRL,TEX=0x58a15856,0x2749c8a8,0x241f5deb
# Positions in Area 1 coordinates. Keep all of Area 1's native interactions in place.
origins=np.array([
    [-2510,430,6740],[0,0,0],[15000,-80,4350],[29200,-390,20300],
    [32200,120,1800],[33600,730,-15000],[14500,120,-14500],[48700,0,7900],
    [50600,-3400,-9000],[62800,-7200,4300],[57900,-6100,24000],[76200,-6300,18500]
],float)
def local_rotate(v,i):
    return v[...,[2,1,0]]*[-1,1,1] if i==0 else v
def point(v,i):
    return local_rotate(np.asarray(v),i)+origins[i]
def arrival(i,j):
    s=info(i)
    if (i,j)==(10,3):p=np.array([-1950.,320.,-820.])
    else:
        variant=next(t[16] for t in info(j)['sec'][1] if t[17]==i)
        p=np.array(sis.pos(next(r for r in s['sec'][2] if r[17]==j and r[16]==variant)))
    y=height(i,*p[[0,2,1]])
    if y is not None:p[1]=y
    return point(p,i)
def gate(i,j):
    r=next((r for r in info(i)['sec'][1] if r[17]==j),None)
    if r is None:return arrival(i,j)
    p=np.array(sis.pos(r));y=height(i,*p[[0,2,1]])
    if y is not None:p[1]=y
    return point(p,i)
# Map-specific profile. Do not infer return travel from the numerical room order.
CAMP=0
ROOMS=tuple(range(len(origins)))
DROPS={(10,3):380.}
DROP_LIPS={(10,3):(30930.,21730.)}
VERGES={(1,2):(720.,-15.,280.,795.)}
# Edge -> groups of closed visual rocks (base, radii/height, seed).
OUTCROPS={
    (1,2):[((11000,-165,45),(835,1740,800),1201),
           ((11580,-130,-365),(710,1290,715),1202),
           ((10560,-80,510),(565,660,525),1203)],
    (1,6):[((4600,-520,-15730),(930,1170,810),1601),
           ((5330,-425,-15810),(670,850,645),1602)]}
# Length along the deck, half span, largest allowed rise above it.
LANDING_SOIL={((1,2),-1):(950.,675.,28.,410.)}
# Native alpha detail can be drawn over another model even at the same height.
LANDING_DETAIL={((1,2),-1):('XfBAW_1__m00_33',250.,480.,850.)}
# Edge, endpoint -> radius, trail RGB multiplier, native RGB multiplier.
# Fit the pale moss at the Area 2 fork without retinting the upper canopy.
LANDING_PALETTE={((1,2),-1):(2070.,(1.04,1.28,1.11),(.99,.99,.99)) if NIGHT else
                             (2210.,(1.43,1.85,1.67),(.77,.77,.77))}
@lru_cache(None)
def network():
    import re
    found=[int(m[1]) for name,t,_ in mapfiles() if t==0x65375d5 and
           (m:=re.search(rf'{MAP.stem}a(\d+)d-info$',name))]
    if len(found)!=len(set(found)):raise ValueError('Duplicate stage room record')
    if set(found)!=set(ROOMS):
        raise ValueError(f'Room placements differ from stage records: {set(found)^set(ROOMS)}')
    sections={i:info(i)['sec'] for i in ROOMS}
    from gates import plan,check_plan
    gates=plan(sections)
    check_plan(gates,sections)
    blocked=[(g['origin'],g['index'],g['issues']) for g in gates if set(g['issues'])-{'one_way'}]
    if blocked:raise ValueError(f'Unresolved physical exits {blocked}')
    net=Networks.read({i:[r[17] for r in s[1]] for i,s in sections.items()})
    net.require(CAMP,DROPS,arrivals={(r[17],i) for i,s in sections.items() for r in s[2]})
    return net
def links(rooms):
    return [e for e in network().trails if e[0] in rooms and e[1] in rooms]
def unit(v):
    return v/max(float(np.linalg.norm(v)),1.e-7)
@lru_cache(None)
def path(i,j):
    if (i,j)==(0,1):
        return np.array([[-1240,108,7420],[-1000,26,7140],[-805,-37,6870],[-728,-90,6580],
              [-570,-97,6260],[-372,-153,5740],[-205,-184,5240]],float),335
    if (i,j)==(1,2):
        return np.array([[4190,-320,2725],[4590,-266,2710],[5150,-160,2700],[6020,-45,2660],
             [6850,90,2610],[7570,145,2570],[8390,130,2550],[9230,59,2560],
             [9890,34,2590],[10500,41,2600],[11100,15,2580]],float),705
    a,b=arrival(i,j),arrival(j,i)
    e,f=gate(i,j),gate(j,i)
    # Use the original approaches at both ends, with extra space for cliffs and switchbacks.
    via={(1,6):[(7100,-7900),(4590,-10900),(3680,-12700)],(3,7):[(39700,22200),(44500,17600)],
         (5,8):[(41200,-10100),(46100,-12200)],(7,8):[(52900,600),(49300,-2200),(44800,-6800),(45100,-10300)],
         (8,9):[(56000,-2400),(59400,-1850)],(9,10):[(54200,4900),(55500,10500),(61200,15000),(62300,18900)],
         (9,11):[(59200,10300),(68100,9900)],(10,11):[(63400,28500),(68500,26500)],
         (10,3):[(50800,25700),(45800,28200),(36300,28100),(32200,25000)]}
    if (i,j)==(10,3):
        f=b+[1600,0,1700]
    v=np.array([a,e,*[[x,0,z] for x,z in via.get((i,j),[])],f,b],float)
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(v[:,[0,2]],axis=0),axis=1))]
    if len(v)>4:v[2:-2,1]=np.interp(dist[2:-2],dist[[1,-2]],v[[1,-2],1])
    # Ease the two vertical transfers into graded paths with a landing.
    if (i,j) in [(8,9),(5,8),(7,8)]:
        v[:,1]=np.interp(dist,dist[[0,-1]],v[[0,-1],1])
    v[0,1]-=18;v[-1,1]-=18
    v[1:-1,1]+=65
    if (i,j)==(10,3):v[-2,1]=b[1]+500
    def soften(pts):
        r=[pts[0]]
        for x,y,z in zip(pts,pts[1:],pts[2:]):
            d=min(2000,np.linalg.norm(y-x)*.40,np.linalg.norm(z-y)*.4)
            r.extend([y+unit(x-y)*d,y+unit(z-y)*d])
        return np.array(r+[pts[-1]])
    return soften(soften(v)),490
def nearest(points,route):
    # Signed height and distance from a point on the trail, horizontal plane only.
    d=np.full(len(points),1.e12); h=d.copy();along=d.copy();s=0.
    for a,b in zip(route,route[1:]):
        v=b-a;l2=float(v[0]**2+v[2]**2)
        if l2<1:continue
        x=points[:,0]-a[0];z=points[:,2]-a[2]
        t=np.clip((x*v[0]+z*v[2])/l2,0,1)
        q=(x-t*v[0])**2+(z-t*v[2])**2;yes=q<d
        d[yes]=q[yes];h[yes]=a[1]+v[1]*t[yes];along[yes]=s+np.sqrt(l2)*t[yes]
        s+=np.sqrt(l2)
    return np.sqrt(d),h,along,s
def write_archive(file,rows):
    dest=OUT/file.relative_to(GAME)
    dest.parent.mkdir(parents=True,exist_ok=True)
    assert len({(n,t) for n,t,b in rows})==len(rows)
    data=arcpack.build(rows,1)
    assert arcpack.read(data)[1]==rows
    tmp=dest.with_suffix('.tmp')
    tmp.write_bytes(data);tmp.replace(dest)
    print(dest.name,len(data),flush=True)
