"""Finish the two triangular gaps in the WestSix meadow after sylvan_west.patch.

Only the display meshes are changed. Both triangles use existing Area 6
vertices. Secondary coverage follows the adjacent Area 1 leaf projection.
"""
import numpy as np

from canopy_sightlines import strip_faces
from fern_paths import encode, texcoord, xyz
from sylvan_west import _Room, _axes, _check, _height, _native
from verdant_west import WEST


def _meadow(room,slot):
    raw,v=room.rows(slot)
    line=_native(np.asarray(WEST)[5:11])
    take=[]
    for k,point in enumerate(line):
        indices=np.flatnonzero((abs(v-point)<.006).all(1))
        # Corner 7 occurs in two native layers. The directed 6->7 meadow
        # edge uses the zero blend. Keep the same split on the new face.
        if k==2:
            indices=indices[raw[indices,27]==0]
        _check(len(indices)==1,'unexpected clearing vertex or material split')
        take.append(indices[0])
    result=raw[take].copy()
    points=xyz(result)+room.origin
    faces=np.array([[0,2,1],[3,5,4]])
    a,b,c=points[faces].transpose(1,0,2)
    normals=np.cross(b-a,c-a)
    _check(np.all(normals[:,1]>.996*np.linalg.norm(normals,axis=1)),
           'meadow does not follow the new walking grade')
    _check(np.max(abs(points[:,1]-_height(_axes(points)[1])+1.25))<.002,
           'meadow corners are not on the graded shelf')
    return result,faces,points


def _leaves(room,slot,points):
    raw,v=room.rows(slot)
    data=np.c_[v,texcoord(raw),raw[:,24:28]]
    def rim(start,peak):
        # Interpolate to the trail edge, retaining all authored UV and
        # opacity knots between it and the two meadow apices.
        a,b=points[[start,peak]]+[0.,2.65,0.]
        line=b-a
        weight=(v-a)@line/(line@line)
        good=(weight>-.0001)&(weight<1.0001)&(np.max(abs(v-a-weight[:,None]*line),axis=1)<.01)
        ids=np.flatnonzero(good)
        ids=ids[np.argsort(weight[ids])]
        rows=data[ids]
        d=_axes(rows[:,:3])[1]
        _check(len(rows)>=3 and d[0]<0<d[-1] and (np.diff(d)>0).all(),
               'missing leaf border or duplicate samples')
        j=np.searchsorted(d,0.)
        base=rows[j-1]+(rows[j]-rows[j-1])*(-d[j-1]/(d[j]-d[j-1]))
        return np.vstack([base,rows[j:]])
    chunks=[]
    indices=[]
    for first in (0,3):
        left= rim(first,first+1)
        right=rim(first+2,first+1)
        _check(np.array_equal(left[-1],right[-1]),'broken leaf apex')
        poly=np.vstack([left[0],right,left[-2:0:-1]])
        n=sum(map(len,chunks))
        corners=n+np.arange(len(poly))
        indices.append(np.c_[corners,np.roll(corners,-1),np.full(len(poly),n+len(poly))])
        chunks.append(np.vstack([poly,poly.mean(0)]))
    vertices=np.concatenate(chunks)
    faces=np.concatenate(indices)
    buf=np.zeros((len(vertices),28),'u1')
    buf[:,:12]=encode(vertices[:,:3],'<f4')
    buf[:,12:20]=[0,127,0,255,73,73,73,127]
    buf[:,20:24]=encode(vertices[:,3:5],'<f2')
    buf[:,24:28]=np.rint(vertices[:,5:]).clip(0,255)
    a,b,c=xyz(buf)[faces].transpose(1,0,2)
    _check(np.all(np.cross(b-a,c-a)[:,1]>1.),'folded leaf face')
    return buf,faces


def patch(a01,a06,key):
    """Return new packed A01 and A06 MOD bytes and a small serializable report."""
    from canopy_trails import append_layers
    from field import mod
    _check(key in ('day','night','sync'),'unknown lighting')
    night=key!='day'
    first=72 if night else 63
    palette={'meadow':(29,17)}
    path,field=_Room(a01,1),_Room(a06,6)
    _check(field.source['meshes']==(72 if night else 61),'expected the original Sylvan clearing')
    meadow,faces,points=_meadow(field,palette['meadow'][night])
    leaves,cover=_leaves(path,first+53,points)
    # Once filled, the moss underlay must be below the entire native fan,
    # including the lower face on the far side of the right-hand pocket.
    _,apron=path.rows(first+57)
    s,d=_axes(apron)
    _check(np.allclose(s,[-2.,1064.,-2.,1064.],atol=.002)
           and np.max(abs(apron[:,1]-_height(d)+2.55))<.002,'expected graded apron')
    apron[:,1]-=48.
    path.move(first+57,apron,bounds=True)
    a01,_=append_layers(bytes(path.data),night,[('fronds',leaves,cover)])
    a06,_=append_layers(a06,night,[('meadow',meadow,faces)],palette)
    model=mod.parse(a06)
    packed=strip_faces(model,model['mesh_list'][-1])+field.origin
    _check(np.array_equal(packed,points[faces]),'packed meadow no longer welded')
    return a01,a06,dict(ground_faces=len(faces),leaf_faces=len(cover),
                        apron_recession=48.,native_corners=len(points))
