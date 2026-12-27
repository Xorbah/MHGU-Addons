"""Offline source analysis of the two Area 5 camera pairs. No game-file writes."""
from collections import Counter
from hashlib import sha256
import json
from math import radians, sin, cos
from pathlib import Path
import re

import numpy as np

from verify_summit_camera import poses, rays

FEET = dict(PairFive1=(32825,841,-12227),PairFive0=(33159,919,-12348),
            WestSheathe1=(32931,832,-11683),WestSheathe0=(33170,882,-11816))
HEADINGS = (-15,0,14,30)
LENGTHS = (300,400,500,600,700)
PITCHES = (0,10,20,30)


def _near(tri):
    # Includes the camera sweep and the final 4->5 shoulder.
    return ((tri.max(1)>=[31800,560,-13000])&(tri.min(1)<=[34400,2400,-10400])).all(1)


def scene(path):
    from field import MOD,entries,mod,origins
    from check_views import scene_faces
    layers = {}
    for name,t,data in entries(path):
        match = re.search(r'm01a(\d\d)n$',name)
        if t!=MOD or not match:
            continue
        area = int(match[1])
        model = mod.parse(data)
        for i,m in enumerate(model['mesh_list']):
            tri = scene_faces(dict(model,mesh_list=[m]),0)+origins[area]
            near = _near(tri)
            if near.any():
                group = 'added' if area==1 and i>=72 else 'native'
                layers[f'{group}/{area}/{i}'] = tri[near].astype(float)
    return layers


def inspect(layers):
    """Count visible-axis candidates separately from an offset foreground grid."""
    names = np.concatenate([np.full(len(v),key,dtype=object) for key,v in layers.items()])
    triangles = np.concatenate(list(layers.values()))
    results = {}
    for name,feet in FEET.items():
        center,near,representative = Counter(),Counter(),{}
        for yaw in HEADINGS:
            a = radians(yaw)
            direction = [sin(a),0.,-cos(a)]
            for (_,d,pitch),eye,target,quad in poses([feet],direction,LENGTHS,PITCHES):
                axis = rays(triangles,eye,target)
                center.update(set(names[axis]))
                if yaw==14 and d==500 and pitch==10:
                    representative = dict(eye=eye.round(2).tolist(),focus=target.tolist(),
                        center=sorted(set(names[axis])))
                # Off-axis samples run from the same camera to a small rectangle
                # around the hunter. They do not assume a captured view matrix.
                delta = 120.*np.array([cos(a),0.,sin(a)])
                candidates = set()
                for other in (target+delta,target-delta,target+[0,90,0],target-[0,60,0]):
                    candidates.update(names[rays(triangles,eye,other)])
                near.update(candidates)
        results[name] = dict(center=dict(sorted(center.items())),near=dict(sorted(near.items())),
                             representative=representative)
    return results


def analyze():
    from field import ROOT
    from verify_pond import ART
    source = ROOT/'summit-night'/ART
    layers = scene(source)
    return dict(scope='Offline sensitivity test. Native static faces and generated scenery are '
                'tested on both sides. Logged world locations are approximate. The camera yaw, '
                'pitch, boom length and focus height are modeled. A hit alone does not identify '
                'the opaque material or imply the camera collision system chose that pose.',
                source_sha256=sha256(source.read_bytes()).hexdigest(),feet=FEET,headings=HEADINGS,
                boom=LENGTHS,pitches=PITCHES,focus_height=100,poses_per_actor=len(HEADINGS)*len(LENGTHS)*len(PITCHES),
                local_faces=sum(map(len,layers.values())),before=inspect(layers))


if __name__=='__main__':
    print(json.dumps(analyze(),indent=2,allow_nan=False))
