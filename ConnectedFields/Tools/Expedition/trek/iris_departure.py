"""Re-fit two connected Area 2 cells on the pinned chase terrain, offline only.

After replacing /* EDGES */ at the end of approaches.generate:
    from iris_departure import refit
    return refit(g, output, summary)

To patch an existing unmodified staged travel_join.h for a fast comparison:
    python -B iris_departure.py --collision m01.arc --tools path/to/converters \
        --source travel_join.h --output new/travel_join.h
No grid regeneration, native actions, floor edits or runtime exceptions.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
from chase_floor import clip
from travel_floor import FloorRoutes, PIN, SHOULDER_PIN, RIM_PIN, BANK_PIN

ROUTES='387ede7adbab2aa11bd3b4aa3e93263e8493fc1875de376688138bbc03b9a526'
HEADERS={PIN:'c025af95dfc8cfdd7d8762627e753db618037383ca9f7214d03ccb0433c17578',
         SHOULDER_PIN:'69d84fd188d1b396cd111ac75b77d55142089cc0f5e6e0af4f1c519e94067b8c',
         RIM_PIN:'d3e48f69c5ace154329d10418f31fb54f5907c1ada695956ef8182174bd99833',
         BANK_PIN:'16665e0df40f0235a6d50a8f82bed282362aca8b1f64fd1c1ab9763d5c5f7cc7'}
TABLES={'21':('5b0a20b28a002e74bf9af79b3efa1b8a2a9fd8ce79d506afb8b1f785c30216a8',50,46,7538.36),
        '52':('1eb10896fd6268b0d306f668d0619101f0efdc4900d14efb8ba62e87a768933f',381,29,10213.38)}
RIM_TABLES={'21':('bcabd9b8d954f5e601f84306c57d13824389d90132634253ef20eb778acc6c41',50,46,7538.36),
            '52':('c506057bdd21adad962b972c3c6880aa519d026409ec7606c269fdc286663aa4',381,29,10213.38)}
BANK_TABLES={'21':('9550a9b9cd8fde815aed9505e1667a46939a12ef4f07e1ba0863c8fb4fcaf452',50,46,7538.36),
            '52':('2094c6bbf16cefc556c7fda7e9edc77b3dcc4b7afaa5193f91c8ca67543e5484',381,29,10213.38)}
NODES=(5107,5106) # East first. Both rows end at the already registered 5108.
POSE=(11272.79,101.52,1982.11)


def check(value,message):
    if not value:
        raise ValueError('Area 2 approach: '+message)


def position(i):
    return 10600+i%85*100,-4000+i//85*100


def clipped_error(faces,x,z,size,y,gx,gz):
    # Differences between two planes reach extrema at the clipped polygon corners.
    worst=0.
    for tri in faces:
        p=tri.tolist()
        for fn in (lambda q:q[0]-x+size,lambda q:x+size-q[0],
                   lambda q:q[2]-z+size,lambda q:z+size-q[2]):
            p=clip(p,fn)
        for u,h,v in p:
            worst=max(worst,abs(y+(u-x)*gx/250.+(v-z)*gz/250.-h))
    return worst


def fit(g,i,raster,wall_mask):
    x,z=position(i)
    tx,tz=position(i+1)
    delta=np.arange(-100,101,25)
    h=raster(g,x+delta,z+delta)
    check(np.isfinite(h).all(),'missing support')
    sx,sz=(h[4,6]-h[4,2])/100.,(h[6,4]-h[2,4])/100.
    y4=round(float(h[4,4])*4.)
    y=y4*.25
    # Same integer gradient and neighborhood as the Area 5 refit. Choose the
    # lowest worst normalized fit. Neither nominal error limit is increased.
    def axis(s):
        k=round(float(s)*250.)
        return np.arange(k-18,k+19)
    xx,zz=np.meshgrid(axis(sx),axis(sz))
    xx,zz=xx.ravel(),zz.ravel()
    fit_y=y+(xx[:,None,None]*delta[None,None,:]+zz[:,None,None]*delta[None,:,None])/250.
    err=abs(h-fit_y)
    inner=err[:,2:7,2:7].max((1,2))
    outer=err.max((1,2))
    score=np.maximum(inner/9.,outer/25.)
    score[np.hypot(xx,zz)>=.45*250.]=np.inf
    best=int(np.argmin(score))
    gx,gz=int(xx[best]),int(zz[best])
    max_step=max(float(abs(np.diff(h,axis=d)).max()) for d in (0,1))
    check(score[best]<=1. and max_step<=20.,'rejected gradient or native step')
    local=g.t[(g.t[:,:,0].min(1)<=x+100)&(g.t[:,:,0].max(1)>=x-100)&
              (g.t[:,:,2].min(1)<=z+100)&(g.t[:,:,2].max(1)>=z-100)]
    near,far=[clipped_error(local,x,z,d,y,gx,gz) for d in (50,100)]
    check(near<=9. and far<=25.,'fit exceeded bounds between grid samples')
    target=np.array((tx,max(g.heights(tx,tz)),tz))
    stored=np.array((tx,round(target[1]*4)*.25,tz))
    # Entire cell including both half-open boundaries. Sample true heights, not
    # fitted heights. Verify continuous native coverage along each outgoing ray.
    points=[]
    for u in range(x-50,x+51,5):
        for v in range(z-50,z+51,5):
            heights=g.heights(u,v)
            check(heights and max(heights)-min(heights)<.01,'stacked or missing floor')
            points.append([u,max(heights),v])
    if i==5107:
        check(abs(max(g.heights(POSE[0],POSE[2]))-POSE[1])<.01,'measured pose mismatch')
        points.append(POSE)
    points=np.asarray(points,float)
    check(wall_mask(g,points).all(),'less than 160 units from a wall')
    run=np.hypot(points[:,0]-tx,points[:,2]-tz)
    peak=float((abs(points[:,1]-target[1])/run).max())
    check(peak<=.42 and run.max()<=213. and
          (abs(points[:,1]-stored[1])<=20.+.46*run).all(),'entry grade or length')
    for start in points:
        for end in (target,stored):
            check(not g.gaps(start,end) and not g.blocked(start,end,90.),'unsupported or blocked ray')
    return dict(center=[x,float(h[4,4]),z],next=stored.tolist(),fit=[y4,gx,gz],
                inner=round(near,6),outer=round(far,6),step=round(max_step,6),
                rays=len(points),peak_grade=round(peak,6))


def bound(table,start,station):
    """Bound additional cost with quantization allowance and final in-cell seed."""
    distance=0.
    i=start
    seen=set()
    while i not in seen:
        seen.add(i)
        row=table[i]
        check(len(row)==5 and row[4]==station and 0<row[3]<=len(table),'invalid downstream link')
        j=row[3]-1
        if i==j:
            return distance+78. # <49.95 in X and Z; seed grade <=max(5/run,.43).
        a,b=position(i),position(j)
        check(len(table[j])==5,'dead end')
        distance+=math.hypot(a[0]-b[0],a[1]-b[1],abs(row[0]-table[j][0])*.25+.25)
        i=j
    raise ValueError('Area 2 approach cycle')


def tables(g):
    return {RIM_PIN:RIM_TABLES,BANK_PIN:BANK_TABLES}.get(g.sha,TABLES)


def base_counts(g):
    return (6701,3472) if g.sha==BANK_PIN else (6699,3470)


def refit(g,source,summary):
    """Return the updated complete header and summary. Preserve the Cedar baseline."""
    from approaches import raster,wall_mask
    check(g.sha in HEADERS and g.route_sha==ROUTES,'unknown terrain or routes')
    if g.sha==PIN:
        return source,summary
    proof={i:fit(g,i,raster,wall_mask) for i in NODES}
    result=dict(summary)
    for road,(pin,station,nstations,maxwalk) in tables(g).items():
        name='approach_2_'+road
        start=source.index('static const TravelCell '+name+'[] = {')+len('static const TravelCell '+name+'[] = {')
        stop=source.index('};',start)
        part=source[start:stop]
        check(sha256(part.encode('ascii')).hexdigest()==pin,'unexpected original '+name)
        matches=list(re.finditer(r'\{([0-9,-]+)\}',part))
        table=[list(map(int,m[1].split(','))) for m in matches]
        info=dict(result[name])
        check((info['valid'],info['linked'],info['cells'],info['stations'],info['maxWalk'])==
              (*base_counts(g),10285,nstations,maxwalk) and len(table)==10285,'unexpected counts')
        corrections={}
        for i in NODES:
            target=table[i+1]
            check(table[i]==[0] and len(target)==5 and target[4]==station and
                  target[0]*.25==proof[i]['next'][1],'unexpected eastward connection')
            row=proof[i]['fit']+[i+2,station]
            table[i]=row
            m=matches[i]
            part=part[:m.start()]+'{'+','.join(map(str,row))+'}'+part[m.end():]
            corrections[i]=dict(proof[i],row=row)
        limit=bound(table,5106,station)
        check(limit<maxwalk,'new approach would change maximum distance')
        info['valid']+=len(NODES)
        info['linked']+=len(NODES)
        check(sum(len(row)==5 for row in table)==info['linked'],'wrong linked count')
        info['refit']=corrections
        result[name]=info
        source=source[:start]+part+source[stop:]
    return source,result


def apply(g,source):
    """Fast path for a previously generated, unmodified, exactly pinned header."""
    check(g.sha in HEADERS and sha256(source.encode('ascii')).hexdigest()==HEADERS[g.sha],
          'unrecognized prior header')
    if g.sha==PIN:
        return source,{}
    valid,linked=base_counts(g)
    counts={'approach_2_'+k:dict(valid=valid,linked=linked,cells=10285,stations=v[2],maxWalk=v[3])
            for k,v in tables(g).items()}
    return refit(g,source,counts)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for opt in ('collision','source','output'):
        cli.add_argument('--'+opt,type=Path,required=True)
    cli.add_argument('--tools',type=Path)
    args=cli.parse_args()
    if args.tools:
        sys.path.insert(0,str(args.tools.resolve()))
    if not __debug__:
        cli.error('Run without -O')
    header,stats=apply(FloorRoutes(args.collision),args.source.read_text(encoding='ascii'))
    data=header.encode('ascii')
    args.output.parent.mkdir(exist_ok=True,parents=True)
    with args.output.open('xb') as f:
        f.write(data)
    print(json.dumps(dict(sha256=sha256(data).hexdigest(),counts=stats),indent=2,allow_nan=False))
