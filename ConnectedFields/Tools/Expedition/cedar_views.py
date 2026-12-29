"""Measured camera positions and ray helpers used by verify_cedar_sight."""
import json
import numpy as np
from field import entries,mod,MOD
from canopy_sightlines import REVIEW,strip_faces

origins=json.loads((REVIEW/'Routes.json').read_bytes())['origins']
def room(rows,n,night=True):
    suffix=f'm01a{n:02}'+('n' if night else 'd')
    blob,=[b for name,t,b in rows if t==MOD and name.endswith(suffix)]
    return mod.parse(blob)
def camera(x,y,z,angle=-1.3265,pitch=9.866,h=170,boom=490):
    f=np.array([np.cos(angle),0,np.sin(angle)])
    right=np.cross(f,[0,1,0])
    a=np.deg2rad(pitch)
    forward=f*np.cos(a)-[0,np.sin(a),0]
    up=np.cross(right,forward)
    eye=np.array([x,y+h,z])-forward*boom
    return eye,np.vstack([right,up,forward]).T
def project(t,cam):
    eye,q=cam
    a=(t-eye)@q
    return a[...,:2]*np.array([463.213,-463.213])/a[...,2:]+[384,216]
def hits(t,cam,px,py):
    eye,q=cam
    direction=q@np.array([(px-384)/463.213,(216-py)/463.213,1.])
    a,b,c=t.transpose(1,0,2)
    u=b-a;v=c-a
    p=np.cross(direction,v)
    den=(p*u).sum(axis=1)
    d=eye-a
    cross=np.cross(d,u)
    with np.errstate(divide='ignore',invalid='ignore'):
        x=(d*p).sum(1)/den
        y=(cross@direction)/den
        z=(cross*v).sum(1)/den
    return [(round(z[i],1),i,int(den[i]>0))for i in np.where((x>=0)&(y>=0)&(x+y<=1)&(z>16))[0]]

views=(
  (camera(26555,605,4075),[(533,110),(523,160),(456,141),(378,112)]),
  (camera(26901,589,4102),[(465,110),(459,160),(367,147)]),
  (camera(33363,484,-3770),[(222,7),(308,12),(384,24),(245,50)]),
  (camera(33402,496,-3938),[(220,7),(308,12),(384,24)]),
)
