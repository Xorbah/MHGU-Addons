"""Offline paired-camera evidence check for the Sylvan sync stage.

    python -B verify_sylvan_pair.py --stage STAGE --output Pair.json Report.json
    python -B verify_sylvan_pair.py --stage STAGE 'First.json#1,3' 'Second.json#2'
    python -B verify_sylvan_pair.py --stage STAGE --replay Pair.json

A report suffix selects 1-based rounds. An optional --profiles HOST GUEST
rechecks the two archived logs and image digests during initial extraction.
Only numeric camera measurements, known pose names, hashes and relevant trace
values are exported. No live process, controller, DLL, or private profile is
needed to replay an exported fixture. The stage must be supplied separately.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from verify_verdant_boom import corrected, _count
import canopy_sightlines as cs
import numpy as np

# Packed deck feet, desired horizontal camera direction expressed as XZ offset.
POSES = {
    'SevenLip': ((51053.512,-119.427,5695.044),(-162.917,462.124)),
    'SevenBank': ((51087.533,-131.359,5589.504),(-162.917,462.124)),
    'EightLeft': ((51175.453,-3728.800,-6255.659),(-481.035,-93.305)),
    'DropLip': ((30912.113,-395.116,21148.025),(368.470,323.002)),
    'FiveBank': ((37262.816,549.231,-11756.674),(-444.766,-205.627)),
    'EightRight': ((51103.873,-3728.800,-5514.825),(-481.034,-93.305)),
}
CONTROL = {'FiveBank','EightRight'}
TRACE = re.compile(rb'\[verdant\] frame (\d+) follow ([\d.]+) -> ([\d.]+) focus ([-\d.]+) ([-\d.]+) ([-\d.]+)')
FORMAT = 'sylvan-pair-1'


def require(condition,message):
    if not condition:
        raise ValueError(message)


def number(x):
    require(type(x) in (float,int) and math.isfinite(x),'Invalid numeric measurement')
    return x


def vector(x):
    require(isinstance(x,(tuple,list)) and len(x)==3,'Expected an XYZ triplet')
    return [number(v) for v in x]


def integer(x,low=0):
    require(type(x) is int and x>=low,'Invalid integer')
    return x


def digest(x):
    require(isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x),'Invalid digest')
    return x


def lens(data):
    require(data['room']==1 and 0<integer(data['hp'])<=250,'Not a living hunter in connected room 1')
    require(data['near']==cs.NEAR and data['fov']==cs.FOV and abs(data['aspect']-cs.ASPECT)<.001,
            'Unexpected camera projection')
    view = {k:vector(data[k]) for k in ('feet','eye','target','up')}
    view['frame'] = integer(data['frame'],1)
    return view


def evidence(rows):
    records = []
    for v in rows:
        row = dict(frame=integer(v['frame'],1),native=number(v['native']),rendered=number(v['rendered']))
        require(not records or row['frame']>records[-1]['frame'],'Unordered or conflicting trace')
        records.append(row)
    return records


def raw_window(buf,target):
    """Repeat the trace selection independently. Reject conflicting duplicates."""
    rows = {}
    for frame,old,new,x,y,z in TRACE.findall(buf):
        if math.dist(target,list(map(float,(x,y,z))))>=4:
            continue
        f = int(frame)
        item = dict(frame=f,native=float(old),rendered=float(new))
        require(f not in rows or rows[f]==item,'Conflicting corrections in one frame')
        rows[f] = item
    return [rows[k] for k in sorted(rows)]


def verify_files(profile,view,row):
    """Match the bounded evidence window to the seat's saved PNG and trace."""
    start,end = integer(view['log_start']),integer(view['log_end'])
    log = Path(profile)/'log.txt'
    require(0<=start<end<=log.stat().st_size and end-start<32*1024*1024,'Bad log window')
    with log.open('rb') as fp:
        fp.seek(start)
        buf = fp.read(end-start)
    image = view['image']
    require(re.fullmatch('[A-Za-z][A-Za-z0-9]{0,30}[.]png',image) and image.endswith(row['name']+'.png'),
            'Unexpected shutter label')
    require(b'[vk] saved shots/'+image.encode('ascii') in buf,'Missing shutter confirmation')
    require(raw_window(buf,row['native']['target'])==row['corrections'],'Trace window differs from the report')
    photo = Path(profile)/'shots'/image
    require(photo.resolve().parent==(Path(profile)/'shots').resolve(),'Unexpected image location')
    require(sha256(photo.read_bytes()).hexdigest()==row['image_sha256'],'Image digest mismatch')


def extract(report,selection=None,profiles=None,source=1):
    """Select completed shutters, never forward arbitrary fields to the fixture."""
    require(report['pair']=='sylvan','Wrong trial')
    require([v.get('slot') for v in report['initial']]==[0,1],'Missing host and guest binding')
    require(len(report['rounds'])<=len(report['schedule']),'Unexpected extra rounds')
    if selection is None:
        require(report.get('complete') is True and len(report['rounds'])==len(report['schedule']),
                'Incomplete report. Select specific finished rounds explicitly.')
        selection = range(1,len(report['rounds'])+1)
    selected = []
    for index in selection:
        require(1<=integer(index,1)<=len(report['rounds']),'Unknown round')
        chunk = report['rounds'][index-1]
        names = chunk['names']
        require(len(names)==2 and names==report['schedule'][index-1],'Wrong scheduled round')
        if report.get('complete'):
            require(not chunk['skipped'] and len(chunk['captures'])==sum(k is not None for k in names),
                    'Missing shutter in claimed complete round')
        for v in chunk['captures']:
            i = integer(v['seat'])
            require(i in (0,1) and v['name'] in POSES and names[i]==v['name'],'Seat or pose mismatch')
            require(v['native']['camera']==v['after']['camera']==report['initial'][i]['lens'],
                    'Different local camera at shutter')
            row = dict(source=integer(source,1),round=index,name=v['name'],seat=i,
                       native=lens(v['native']),after=lens(v['after']),
                       corrections=evidence(v['corrections']),image_sha256=digest(v['image_sha256']))
            require(abs(number(v['boom'])-math.dist(row['native']['eye'],row['native']['target']))<.01,
                    'Incorrect native length in report')
            if profiles is not None:
                verify_files(profiles[i],v,row)
            selected.append(row)
    require(selected,'No successful shutter in selection')
    return selected


def read_reports(specs,profiles=None):
    rows = []
    for source,spec in enumerate(specs,1):
        path,sep,rounds = str(spec).partition('#')
        indices = list(map(int,rounds.split(','))) if sep else None
        data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        rows.extend(extract(data,indices,profiles,source))
    return rows


def angles(view,name):
    feet,bearing = POSES[name]
    eye,target = np.array(view['eye']),np.array(view['target'])
    dx,dy,dz = eye-target
    x,z = bearing
    yaw = math.degrees(math.atan2(x*dz-z*dx,x*dx+z*dz))
    tilt = math.degrees(math.atan2(dy,math.hypot(dx,dz)))
    require(math.dist(view['feet'],feet)<4 and
            math.dist(target,np.array(view['feet'])+[0.,170.,0.])<5,'Wrong hunter focus at '+name)
    require(abs(yaw)<=3.16 and abs(tilt)<=1.16,'Wrong camera angle at '+name)
    length = float(np.linalg.norm(eye-target))
    require(175<=length<=cs.BOOM+.01 and abs(np.linalg.norm(view['up'])-1)<.01
            and abs(np.dot(view['up'],(eye-target)/length))<.01 and view['up'][1]>.99,
            'Unexpected follow-camera basis')
    return round(yaw,4),round(tilt,4),length


def inspect_view(row):
    name = row['name']
    require(name in POSES and integer(row['seat']) in (0,1),'Unknown pose or seat')
    v,a = row['native'],row['after']
    for item in (v,a):
        integer(item['frame'],1)
        for key in ('feet','eye','target','up'):
            vector(item[key])
    require(0<=a['frame']-v['frame']<=90 and math.dist(v['eye'],a['eye'])<2 and
            math.dist(v['feet'],a['feet'])<1,'Shutter not stable')
    yaw,tilt,native = angles(v,name)
    angles(a,name)
    prediction = corrected([v['eye']],[v['target']])[0]
    expected = float(np.linalg.norm(prediction-v['target']))
    changed = native-expected>.01
    events = evidence(row['corrections'])
    # The callback logs every 30th render frame. Require nearby evidence in
    # addition to the supplied hold window. Never claim an exact shutter sample.
    close = [e for e in events if v['frame']-65<=e['frame']<=a['frame']+3]
    matching = all(abs(e['native']-native)<=.15 and abs(e['rendered']-expected)<=.15
                   and e['native']>e['rendered'] for e in events)
    if name in CONTROL:
        status = 'native control' if not changed and not events else 'control did not stay native'
    elif changed and close and matching:
        status = 'correction corroborated'
    else:
        status = 'missing or mismatched correction'
    return dict(yaw_error_deg=yaw,pitch_deg=tilt,native_boom=round(native,4),
                modeled_boom=round(expected,4),status=status)


def geometry(stage):
    path = Path(stage)
    if path.is_dir():
        path = path/'mods/Connected Frontier/romfs/nativeNX/arc/stage/m01n/a01.arc'
    source = (cs.REVIEW/'Routes.json').read_bytes()
    origins = json.loads(source)['origins']
    require(len(origins)==12,'Missing room origin')
    _,tri,mesh,faces,layers = cs._scene(path,True,origins)
    require(np.isfinite(tri).all(),'Nonfinite scenery')
    lo,hi = tri.min(1),tri.max(1)
    meta = dict(archive_sha256=sha256(path.read_bytes()).hexdigest(),routes_sha256=sha256(source).hexdigest())
    return (tri,lo,hi,cs._tiles(lo,hi),mesh,faces,layers),meta


def audit(rows,scene,meta,*,files_checked=False):
    """Evaluate all selected shutters, including native controls on each seat."""
    require(rows,'No paired captures')
    details = [inspect_view(row) for row in rows]
    pairs = {(row['seat'],row['name']) for row in rows}
    require(len(pairs)==len(rows),'Duplicate seat and pose. Select non-overlapping rounds.')
    missing = [[i,k] for i in (0,1) for k in POSES if (i,k) not in pairs]
    eye,target,up = (np.array([r['native'][key] for r in rows]) for key in ('eye','target','up'))
    proposed = corrected(eye,target)
    before,before_hits = _count(scene,eye,target,up,variable=True)
    after,after_hits = _count(scene,proposed,target,up,variable=True)
    fixed = controls = 0
    output = []
    for j,(row,info) in enumerate(zip(rows,details)):
        fixed += int(info['status']=='correction corroborated')
        controls += int(info['status']=='native control')
        def sample(v):
            return dict(frame=integer(v['frame'],1),**{k:vector(v[k]) for k in ('eye','target','feet','up')})
        output.append(dict(source=integer(row['source'],1),round=integer(row['round'],1),
                           name=row['name'],seat=row['seat'],native=sample(row['native']),after=sample(row['after']),
                           image_sha256=digest(row['image_sha256']),corrections=evidence(row['corrections']),
                           **info,native_hits=before_hits.get(j,[]),modeled_hits=after_hits.get(j,[])))
    corroborated = fixed+controls==len(rows)
    return dict(format=FORMAT,archive_sha256=digest(meta['archive_sha256']),
                routes_sha256=digest(meta['routes_sha256']),source_windows_and_images_checked=bool(files_checked),
                lens=dict(near=cs.NEAR,vertical_fov=cs.FOV,aspect=cs.ASPECT),views=output,
                counts=dict(captures=len(rows),corrections=fixed,native_controls=controls,
                            native=before,modeled=after),
                missing=missing,complete=not missing,
                verified=not missing and corroborated and after['solid_poses']==0,
                selected_verified=corroborated and after['solid_poses']==0,
                scope='Measured native eyes and periodic depth-translation logs. Controls have no logged '
                      'translation in the sampled interval. Modeled static visibility tests the center and '
                      'near plane. Unlogged frames, image contents and moving actors are not verified.')


def check(stage,reports,*,profiles=None):
    if isinstance(reports,(str,Path)):
        reports = [reports]
    rows = read_reports(reports,profiles)
    scene,meta = geometry(stage)
    return audit(rows,scene,meta,files_checked=profiles is not None)


def replay(stage,fixture):
    data = json.loads(Path(fixture).read_text(encoding='utf-8-sig'))
    require(data['format']==FORMAT,'Unsupported paired fixture')
    scene,meta = geometry(stage)
    require(data['archive_sha256']==meta['archive_sha256'],'Wrong sync stage archive')
    result = audit(data['views'],scene,meta,files_checked=data['source_windows_and_images_checked'])
    require(result==data,'Stored paired measurements or visibility results changed')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage',required=True,type=Path,help='Sync stage folder or the packed a01.arc')
    p.add_argument('--profiles',nargs=2,type=Path,metavar=('HOST','GUEST'))
    p.add_argument('--replay',type=Path,help='Verify the previously exported fixture against this stage')
    p.add_argument('--output',type=Path,help='New sanitized fixture. Never overwrites existing data.')
    p.add_argument('--partial',action='store_true',help='Return success for a verified subset with explicit coverage gaps')
    p.add_argument('reports',nargs='*',help='One or more completed reports, optionally suffixed #1,3,4')
    a = p.parse_args()
    if a.replay:
        if a.reports or a.profiles or a.output:
            p.error('Use --replay with only --stage and optional --partial')
        result = replay(a.stage,a.replay)
    else:
        if not a.reports:
            p.error('Provide a report or a fixture to replay')
        result = check(a.stage,a.reports,profiles=a.profiles)
        if a.output:
            encoded = json.dumps(result,allow_nan=False,ensure_ascii=True,indent=2)
            with a.output.open('x',encoding='utf-8') as f:
                f.write(encoded+'\n')
    summary = {k:v for k,v in result.items() if k!='views'}
    summary['review'] = [[v['seat'],v['name'],v['status']] for v in result['views']
                         if v['modeled_hits'] or v['status'] not in ('native control','correction corroborated')]
    print(json.dumps(summary,allow_nan=False,indent=2))
    return 0 if result['verified'] or (a.partial and result['selected_verified']) else 1


if __name__=='__main__':
    raise SystemExit(main())
