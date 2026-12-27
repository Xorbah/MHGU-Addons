"""Test measured camera rays against nearby packed triangles, independent of stage.
Only solid two-sided geometry is modeled. Review the captured frame separately.
"""
from math import dist, isfinite, radians, tan, sqrt
from conversion_camera import _xyz, _sub, _dot, _normal, EPS


def unit(v):
    length=sqrt(_dot(v,v))
    if length<=EPS:
        raise ValueError('Missing view axis')
    return tuple(x/length for x in v)


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def compare_pose(before, replay, revisit):
    """Distinguish a fixed-camera mesh comparison from a new walk to the same spot."""
    if before['lens'] != replay['lens'] or before['feet'] != replay['feet']:
        raise ValueError('Reproject the original view without moving the actor or camera')
    if not before['rays'] == replay['rays'] == revisit['rays']:
        raise ValueError('Use one sampling grid for the comparison')
    old,new = (_xyz(frame['feet']) for frame in (before,revisit))
    a,b = (frame['lens'] for frame in (before,revisit))
    return dict(original=before['image'],revisit=revisit['image'],
                original_center=before['center'],replayed_center=replay['center'],
                revisit_center=revisit['center'],
                hit_rays=[frame['hit_rays'] for frame in (before,replay,revisit)],
                horizontal_offset=round(dist(old[::2],new[::2]),3),
                eye_offset=round(dist(_xyz(a['eye']),_xyz(b['eye'])),3),
                same_pose=(old==new and a==b))


def inspect(view,faces,grid=9):
    """Sample a full viewport between the near plane and subject depth.
    Angles are vertical degrees. Keep the nearest face on each visible ray.
    """
    eye,target,up=(_xyz(view[k]) for k in ('eye','target','up'))
    fov,aspect,near=(view[k] for k in ('vertical_fov','aspect','near'))
    direction=_sub(target,eye)
    distance=sqrt(_dot(direction,direction))
    if not (all(isfinite(x) for x in (fov,aspect,near)) and 0<fov<179 and aspect>0
            and 0<near<distance and type(grid)==int and 3<=grid<=41 and grid%2):
        raise ValueError('Expected a valid measured lens and an odd sampling grid')
    forward=unit(direction)
    right=unit(cross(forward,up))
    vertical=unit(cross(right,forward))
    height=tan(radians(fov)/2)
    triangles=[]
    for face in faces:
        a,b,c=map(_xyz,face['xyz'])
        normal=_normal(a,b,c)
        ab,ac=_sub(b,a),_sub(c,a)
        # The packed source name identifies a physical face or mesh.
        if not isinstance(face['part'],str) or not face['part']:
            raise ValueError('Unidentified part')
        triangles.append((face['part'],a,ab,ac,normal))
    if not triangles:
        raise ValueError('Missing nearby triangles')
    axis=None
    count={}
    for y in range(grid):
        for x in range(grid):
            u=height*aspect*(2*(x+.5)/grid-1)
            v=height*(1-2*(y+.5)/grid)
            ray=tuple(forward[i]+u*right[i]+v*vertical[i] for i in range(3))
            nearest=None
            for part,a,ab,ac,normal in triangles:
                det=_dot(normal,ray)
                if abs(det)<EPS:
                    continue
                # Ray's forward component is one, so t measures depth, not
                # Euclidean distance. Clip the near plane before testing hits.
                t=_dot(_sub(a,eye),normal)/det
                if t<near or t>distance or (nearest and t>=nearest[0]):
                    continue
                q=tuple(eye[i]+ray[i]*t-a[i] for i in range(3))
                denom=_dot(cross(ab,ac),normal)
                s=_dot(cross(q,ac),normal)/denom
                r=_dot(cross(ab,q),normal)/denom
                if s>=-EPS and r>=-EPS and s+r<=1+EPS:
                    nearest=(t,part)
            if nearest:
                depth,part=nearest
                count[part]=count.get(part,0)+1
                if x==y==grid//2:
                    axis=dict(part=part,depth=round(depth,4))
    return dict(center=axis,rays=grid*grid,hit_rays=sum(count.values()),
                nearest_parts=dict(sorted(count.items())))
