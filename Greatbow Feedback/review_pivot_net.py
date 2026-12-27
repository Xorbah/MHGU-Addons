"""Compare live pivot recordings by native release, not wall-clock frame number.
For clean runs with equal counters only. Check owner/native bindings in the logs.
"""
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def delta(a,b):
    return (a-b+180)%360-180


def angle(a,b):
    return math.degrees(math.atan2(b[0]-a[0],b[2]-a[2]))


def release(poses,shots):
    if not poses or not shots:
        return None
    # The flight buffer can retain a stopped shell. Use the first contiguous
    # stretch of forward travel and compare positions at common ranges.
    points=[]
    yaw=shots[0]['flight']
    dx,dz=math.sin(math.radians(yaw)),math.cos(math.radians(yaw))
    for row in shots:
        pt=row['arrow']
        if (not any(pt) or not all(abs(v)<1e6 for v in pt)
                or any(0 < abs(v) < 1e-30 for v in pt)):
            break  # GU has returned this shell to its pool
        if points:
            advance=(pt[0]-points[-1][0])*dx+(pt[2]-points[-1][2])*dz
            if advance < -1:
                break
            if advance<1:
                continue
        points.append(pt)
    if not points:
        return None
    a,b=poses[0],poses[-1]
    travel=math.dist(points[0][::2],points[-1][::2])
    return dict(start=a['bow'],end=b['bow'],first=a['t'],last=b['t'],
                turn=delta(b['bow'],a['bow']),aimSamples=len(poses),
                launch=shots[0]['t'],heading=yaw,pathLength=travel,positions=len(points),
                pathHeading=angle(points[0],points[-1]) if travel>10 else None,
                points=points,angles=[(r['t'],r['bow']) for r in poses])


def compare(a,b):
    result=dict(bowError=abs(delta(a['end'],b['end'])),velocityError=abs(delta(a['heading'],b['heading'])),
                launchLag=b['launch']-a['launch'])
    if a['pathHeading'] is not None and b['pathHeading'] is not None:
        result['pathError']=abs(delta(a['pathHeading'],b['pathHeading']))
    # Compare measured world coordinates at equal forward distance. This
    # avoids mistaking transport or frame-rate differences for spatial errors.
    az=math.radians(a['heading'])
    def distance(p):
        start=a['points'][0]
        return (p[0]-start[0])*math.sin(az)+(p[2]-start[2])*math.cos(az)
    def point(points,d):
        for p,q in zip(points,points[1:]):
            u,v=distance(p),distance(q)
            if u<=d<=v and v>u:
                return [x+(y-x)*(d-u)/(v-u) for x,y in zip(p,q)]
    separation=[]
    for d in (50,100,200,300,500,750,1000,1500,2000):
        p,q=point(a['points'],d),point(b['points'],d)
        if p and q:
            separation.append((d,math.dist(p,q)))
    result['separation']=separation
    lag=[]
    for amount in (5,10,15,20,25,30):
        def cross(trace):
            return next((t for t,y in trace if delta(y,a['start'])*(1 if a['turn']>0 else -1)>=amount),None)
        t,u=cross(a['angles']),cross(b['angles'])
        if t and u:
            lag.append(u-t)
    result['crossings']=len(lag)
    if lag:
        result['medianTurnLag']=statistics.median(lag)
    return result


def score(path):
    aims,shots=defaultdict(list),defaultdict(list)
    clients=set()
    with path.open() as stream:
        for line in stream:
            if not line.rstrip().endswith('}'):
                continue
            r=json.loads(line)
            i,s,n=r['client'],r['slot'],r['count']
            clients.add(i)
            if r['phase'] in (2,3) and r['grip'] and 'bow' in r:
                aims[i,s,n+1].append(r)
            if r['phase']==4 and r['launched'] and 'velocity' in r and math.hypot(*r['velocity'][::2])>1:
                shots[i,s,n].append(r)
    results=[]
    for owner,s,n in sorted(shots):
        if owner!=s+1:
            continue
        a=release(aims[owner,s,n],shots[owner,s,n])
        if not a:
            continue
        for i in sorted(clients-{owner}):
            b=release(aims[i,s,n],shots[i,s,n])
            out=dict(shooter=owner,observer=i,shot=n,ownerTurn=a['turn'],ownerHeading=a['heading'])
            if b:
                out.update(observerTurn=b['turn'],observerHeading=b['heading'],
                           positionCounts=[a['positions'],b['positions']],**compare(a,b))
            results.append(out)
    return results


def pose_log(folder,clients):
    """Use attachment callbacks for the exact release frame, even when the
    external probe misses the last draw sample under load."""
    out={}
    for i in clients:
        for line in (folder/f'p{i}'/'log.txt').read_text(errors='replace').splitlines():
            if line.startswith('[gb-pose] '):
                fields=line.split()
                if len(fields)==18 and fields[1]=='4' and fields[4]=='1':
                    out.setdefault((i,i,int(fields[3])),int(fields[5])*360/65536)
            if line.startswith('[gb-observer] ') and len(line.split())==8 and all('=' in x for x in line.split()[1:]):
                fields=dict(f.split('=') for f in line.split()[1:])
                if fields['phase']=='4':
                    out.setdefault((i,1+int(fields['slot']),int(fields['count'])),float(fields['bow']))
    return out


def observer_trace(folder,clients):
    """Compare the finished attached mesh with each replica's applied aim."""
    frames=defaultdict(list)
    for i in clients:
        for line in (folder/f'p{i}'/'log.txt').read_text(errors='replace').splitlines():
            if not line.startswith('[gb-observer] ') or len(line.split())!=8:
                continue
            fields=dict(f.split('=') for f in line.split()[1:])
            if fields['phase'] not in ('2','3'):
                continue
            key=(i,1+int(fields['slot']),1+int(fields['count']))
            base=int(fields['base'])*360/65536
            applied=int(fields['yaw'])*360/65536
            bow=float(fields['bow'])
            frames[key].append((delta(bow,base),abs(delta(bow,applied))))
    return {key:dict(firstTurn=rows[0][0],minTurn=min(v for v,e in rows),
                     maxTurn=max(v for v,e in rows),frames=len(rows),
                     maxMeshError=max(e for v,e in rows))
            for key,rows in frames.items()}


def audit(path):
    results=score(path)
    clients=sorted({r['shooter'] for r in results}|{r['observer'] for r in results})
    poses=pose_log(path.parent,clients)
    traces=observer_trace(path.parent,clients)
    for r in results:
        s,n,i=r['shooter'],r['shot'],r['observer']
        if (i,s,n) in traces:
            r['observerDraw']=traces[i,s,n]
        if (s,s,n) in poses and (i,s,n) in poses:
            r['releasePoseError']=abs(delta(poses[s,s,n],poses[i,s,n]))
    return results


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
