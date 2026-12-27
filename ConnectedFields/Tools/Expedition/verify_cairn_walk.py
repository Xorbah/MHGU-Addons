"""Relate each live screenshot request to the sampler and record the route offsets."""
import csv
import json
from math import dist
from build_duet import BASE, digest
from conversion_camera import _capture
from verify_summit_camera import FEET

REVIEW = BASE/'Cairn'
STATIONS = {'Camp':(5530,5030,4790,4510,4300,4110),'Bend':(-10040,-11550,-12100,-12400)}


def xyz(row,prefix=''):
    return [float(row[prefix+c]) for c in 'xyz']


def positions(live,seat,slot):
    base=live/seat
    pre=('host_','guest_')[slot]
    with (live/'observations.csv').open(newline='') as fp:
        actual={int(r[pre+'frame']):xyz(r,pre) for r in csv.DictReader(fp)}
    with (base/'Hike.csv').open(newline='') as fp:
        walk=list(csv.DictReader(fp))
    assert walk and all(r['room']=='1' and int(r['hp'])>0 for r in walk)
    commands=(base/'input.txt').read_text().splitlines()
    log=(live/(seat+'.txt')).read_text(errors='replace').splitlines()
    assert any('cairn-night/mods/' in l for l in log)
    rows=[]
    for location,values in STATIONS.items():
        for threshold in values:
            tag=location+str(abs(threshold))
            name=tag+'.png'
            assert commands.count('shot '+tag)==1
            capture,=[l for l in log if '[vk] saved shots/'+name+' ' in l]
            assert _capture(base,name)
            event=next(r for r in walk if float(r['z'])<=threshold)
            pos=xyz(event)
            frame=int(event['frame'])
            assert actual[frame]==pos
            rows.append(dict(image=name,sha256=digest(base/name),saved=capture[:14],
                             request_frame=frame,request_position=pos))
    nearest=[]
    for target in FEET:
        def error(r):
            return dist(target[::2],xyz(r)[::2])
        r=min(walk,key=error)
        nearest.append(dict(reference=target,closest=xyz(r),frame=int(r['frame']),
                            offset_xz=round(error(r),3)))
    return dict(views=rows,approaches=nearest)


def check(root=REVIEW):
    manifest=json.loads((root/'Run.json').read_text())
    changes=json.loads((root/'Camp/Camp.json').read_text())
    assert manifest['stage']==changes['stage']
    return dict(scope='Live two-hunter route, original gameplay camera. Positions are at the input '
        'requests. The renderer saves a later frame. Review visibility in the images. '
        'Camera angles in the low-angle sweep are modeled separately.',
        stage=manifest['stage'],seats={name:positions(root/'Live',name,i)
            for i,name in enumerate(('HunterA','HunterB'))})


if __name__=='__main__':
    data=check()
    (REVIEW/'Walk.json').write_text(json.dumps(data,indent=2)+'\n')
    for key,r in data['seats'].items():
        print(key,len(r['views']),r['approaches'])
