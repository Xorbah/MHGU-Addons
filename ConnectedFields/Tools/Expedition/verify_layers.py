"""Replay both recorded tracks on the packed floors, independently of the map builder."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path

import numpy as np

from field import ROOT, entries, sbc
from survey_layers import BACKUP, REVIEW, TRACE, records, sha

ARCHIVE=Path('mods/Connected Frontier/romfs/nativeNX/loc/arc/stage/map_com/m01.arc')
REPORT=REVIEW/'Height/Layer checks.json'
INSTALLED=REPORT.with_name('Installed.json')


FIRST,LAST=2396,2451
SPACING=15.
LIMIT=50.


def target(label='Night'):
    """After publication, always check the files actually read by the launchers."""
    if INSTALLED.exists():
        return ROOT/({'Day':'frontier','Night':'frontier-night'}[label])/ARCHIVE
    return ROOT/('height-'+label.lower())/ARCHIVE


class Floors:
    """Index all upward g00 triangles in XZ. Never select by the observed Y."""

    def __init__(self,filename):
        parts=entries(filename)
        def pick(tail):
            return next(b for n,t,b in parts if t==sbc.T_SBC and 'm01a01d' in n and n.endswith(tail))
        blob=pick('g00')
        assert blob==pick('g00-shell'),'different ground and shell collision'
        m=sbc.parse(blob)
        vertices=np.frombuffer(m['verts'],'<f4').reshape(-1,4)[:,:3].astype(float)
        indices=np.frombuffer(m['tris'],'<u2').reshape(-1,16)[:,6:9].astype(int)
        for part in m['parts']:
            _,_,start,count,offset,_=part['pairs']
            indices[start:start+count]+=offset
        triangles=vertices[indices]
        assert np.isfinite(triangles).all()
        self.a,b,c=triangles.transpose(1,0,2)
        self.u=b-self.a
        self.v=c-self.a
        self.det=self.u[:,0]*self.v[:,2]-self.u[:,2]*self.v[:,0]
        low=np.floor((triangles.min(1)[:,[0,2]]-.01)/500).astype(int)
        high=np.floor((triangles.max(1)[:,[0,2]]+.01)/500).astype(int)
        bins=defaultdict(list)
        for i in np.flatnonzero(self.det<-.0001):
            for x in range(low[i,0],high[i,0]+1):
                for z in range(low[i,1],high[i,1]+1):
                    bins[x,z].append(i)
        self.bins={k:np.array(v,int) for k,v in bins.items()}

    def heights(self,x,z):
        ids=self.bins.get((math.floor(x/500),math.floor(z/500)))
        if ids is None:return []
        a,u,v=self.a[ids],self.u[ids],self.v[ids]
        dx=x-a[:,0]
        dz=z-a[:,2]
        p=(dx*v[:,2]-dz*v[:,0])/self.det[ids]
        q=(dz*u[:,0]-dx*u[:,2])/self.det[ids]
        inside=(p>=-1.e-6)&(q>=-1.e-6)&(p+q<=1.000001)
        return sorted(set((a[:,1]+p*u[:,1]+q*v[:,1])[inside].tolist()))


def sweep(points):
    """Include each real marker exactly once and interpolate the horizontal track."""
    for k,(x,z) in enumerate(points):
        if k:
            count=max(1,math.ceil(math.dist((x,z),(a,b))/SPACING))
            for j in range(1,count):
                t=j/count
                yield FIRST+k-1,t,a+(x-a)*t,b+(z-b)*t
        yield FIRST+k,0.,x,z
        a,b=x,z


def scan(points,old,new):
    probes=[]
    jumps=[]
    previous=None
    peak=0.
    for seq,fraction,x,z in sweep(points):
        before,after=old.heights(x,z),new.heights(x,z)
        split=lambda h:bool(h and h[-1]-h[0]>LIMIT)
        probe=dict(sequence=seq,fraction=round(fraction,6),xz=[round(x,3),round(z,3)],
                   before=[round(y,3) for y in before],after=[round(y,3) for y in after],
                   old_split=split(before),new_split=split(after))
        # A gap can disappear at sample points by turning into a vertical step.
        # Compare the upper and lower envelopes independently to catch this.
        if previous and after:
            step=max(abs(previous[i]-after[i]) for i in (0,-1))
            peak=max(peak,step)
            if step>LIMIT:jumps.append(dict(xz=probe['xz'],step=round(step,3)))
        previous=after
        probes.append(probe)
    def counts(rows):
        return dict(points=len(rows),before_split=sum(r['old_split'] for r in rows),
                    after_split=sum(r['new_split'] for r in rows),
                    before_missing=sum(not r['before'] for r in rows),
                    after_missing=sum(not r['after'] for r in rows))
    return dict(markers=counts([r for r in probes if not r['fraction']]),sweep=counts(probes),
                max_step=round(peak,3),steps_over_limit=jumps,samples=probes)


def walks(old,new):
    """Keep support under the original hunter coordinates, including the two live hunters."""
    count,changed,peak=0,0,0.
    failures,old_missing=[],[]
    with (REVIEW/'Traversal/Route samples.csv').open(newline='') as fp:
        rows=[(r['phase'],int(r['frame']),*[float(r[k]) for k in 'xyz']) for r in csv.DictReader(fp)]
    registered=len(rows)
    with (TRACE/'observations.csv').open(newline='') as fp:
        for r in csv.DictReader(fp):
            for s in ('host','guest'):
                rows.append((s,int(r[s+'_frame']),*[float(r[s+'_'+k]) for k in 'xyz']))
    for source,frame,x,y,z in rows:
        count+=1
        a,b=old.heights(x,z),new.heights(x,z)
        if not a:
            old_missing.append(dict(source=source,frame=frame,xyz=[x,y,z],new_floors=b))
            continue
        nearest=min(a,key=lambda h:abs(h-y))
        shift=min((abs(h-nearest) for h in b),default=None)
        if shift is not None:
            peak=max(peak,shift)
            changed+=shift>.01
        # Allow at most one game unit of quantization when rebuilding an
        # existing seam. An improvement that changes support is flagged too.
        if shift is None or shift>1.:
            failures.append(dict(source=source,frame=frame,xyz=[x,y,z],old_floor=nearest,new_floors=b))
    return dict(samples=count,registered_walk=registered,release_hunters=count-registered,
                previously_unsupported=len(old_missing),previous_gaps=old_missing,
                changes_over_0_01_units=changed,
                max_support_shift=round(peak,4),regressions=len(failures),examples=failures[:12])


def approaches(pairs,old,new):
    """Repeat the failed return on parallel lines up to 240 units either side."""
    results=[]
    for seat,j in [('host',2),('guest',3)]:
        points=np.asarray([r[j] for r in pairs])[:,[0,2]]
        diff=np.gradient(points,axis=0)
        normals=diff[:,[1,0]]*np.array([1,-1])
        length=np.linalg.norm(normals,axis=1)
        assert (length>0).all()
        for d in (-240,-120,-60,60,120,240):
            line=points+normals*(d/length)[:,None]
            row=scan(line.tolist(),old,new)
            results.append(dict(seat=seat,offset=d,**row['sweep'],max_step=row['max_step']))
    return results


def landing(old,new):
    path=[]
    with (REVIEW/'Traversal/Route samples.csv').open(newline='') as fp:
        for r in csv.DictReader(fp):
            if r['phase']=='6-4' and 21561<=int(r['frame'])<=21571:
                path.append([float(r[k]) for k in 'xz'])
    assert len(path)>=3
    probes=[]
    for a,b in zip(path,path[1:]):
        for p in np.linspace(a,b,int(math.ceil(math.dist(a,b)))+1):
            probes.append(tuple(p))
    before=[old.heights(*p) for p in probes]
    after=[new.heights(*p) for p in probes]
    return dict(points=len(after),before_missing=sum(not h for h in before),
                after_missing=sum(not h for h in after),
                max_step=round(max((abs(a[-1]-b[-1]) for a,b in zip(after,after[1:]) if a and b),default=0.),3))


def verify(archive=None):
    if archive is None:archive=target()
    original=BACKUP/'Night.arc'
    recorded=json.loads((TRACE/'Build.json').read_text())['collision']
    assert sha(original)==recorded
    current=sha(archive)
    old=Floors(original)
    new=old if recorded==current else Floors(archive)
    pairs=[r for r in records() if FIRST<=r[0]<=LAST]
    assert [r[0] for r in pairs]==list(range(FIRST,LAST+1))
    tracks={name:scan([(r[i][0],r[i][2]) for r in pairs],old,new)
            for name,i in (('host',2),('guest',3))}
    regression=walks(old,new)
    bands=approaches(pairs,old,new)
    cap=landing(old,new)
    passed=all(not (v['sweep']['after_split'] or v['sweep']['after_missing'] or v['steps_over_limit'])
               for v in tracks.values()) and not regression['regressions']
    # A restored sample must have a floor at the observed height. A bridge
    # high above the original route is not a valid replacement.
    passed=passed and all(any(abs(y-row['xyz'][1])<1. for y in row['new_floors'])
                          for row in regression['previous_gaps'])
    passed=passed and not cap['after_missing'] and cap['max_step']<40 and all(
        not row['after_split'] and not row['after_missing'] and row['max_step']<=LIMIT for row in bands)
    assert sha(archive)==current,'collision changed during verification'
    return dict(before_sha256=recorded,sha256=current,passed=passed,
                scope='Offline collision replay at recorded marker XZ coordinates.',
                range=[FIRST,LAST],maximum_spacing=SPACING,vertical_limit=LIMIT,
                tracks=tracks,hunters=regression,nearby_approaches=bands,landing=cap)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arc',type=Path,default=target())
    parser.add_argument('--diagnostic',action='store_true',help='Print results without writing the acceptance report.')
    args=parser.parse_args()
    result=verify(args.arc)
    print(result['sha256'],result['passed'])
    for seat,test in result['tracks'].items():
        print(seat,test['markers'],test['sweep'],'max step',test['max_step'])
        bad=[r for r in test['samples'] if not r['after'] or r['new_split']]
        if bad:print('first/last failures',bad[0],bad[-1])
        if test['steps_over_limit']:print('large steps',test['steps_over_limit'][:3])
    print(result['hunters'])
    if not args.diagnostic:
        if not result['passed']:raise SystemExit('layer verification failed')
        REPORT.parent.mkdir(exist_ok=True)
        REPORT.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
