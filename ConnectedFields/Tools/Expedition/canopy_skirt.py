"""Feathered visual returns and two sparse fern borders at Frontier Area 6.

layers(m, originals, night) consumes a decoded Area 1 MOD and the unmodified
room blobs. It returns ([(material, raw_vertices, local_indices)], stats).
No edits to the originals, floor, collision, paths or room tables.
"""
import numpy as np

from canopy_sightlines import strip_faces, center_hits
from fern_paths import PALETTE, encode, field_noise, xyz


# Packed world coordinates, used only to identify existing, connected edges.
# Each anchor has an exact counterpart on the visual substrate 36 units below.
_SPUR = ((15031.089,-12.138,-8419.868), (15464.102,54.706,-8169.868),
         (15805.608,78.834,-8261.374))
_EAST = ((20379.169,49.536,-11683.010), (21062.184,140.042,-11866.022),
         (21678.212,6.716,-10933.008))

# Captured 768x432 TrialNight views. The geometry is shared by the day model.
_CAMERA = {
    'SpurRise': ((14624.008789,155.174103,-6630.261230),(14740.769531,70.153320,-7098.490234)),
    'EastLip': ((20796.099609,299.199493,-10370.660156),(20912.859375,214.178711,-10838.889648)),
}


def _check(value,why):
    if not value:
        raise ValueError(why)


def _edges(faces,points):
    """Require an actual edge at the surveyed XYZ, not a nearby loose vertex."""
    anchors = []
    for a,b in zip(points,points[1:]):
        found = []
        for start,end in ((0,1),(1,2),(2,0)):
            ok = ((abs(faces[:,start]-a)<.01).all(1) &
                  (abs(faces[:,end]-b)<.01).all(1))
            found.extend(faces[ok][:,[start,end]])
        _check(len(found)==1,'Missing or duplicated native shelf edge')
        first,last = found[0]
        if anchors:
            _check(np.array_equal(anchors[-1],first),'Broken native lip seam')
        else:
            anchors.append(first)
        anchors.append(last)
    return np.asarray(anchors)


def _carrier(anchors,substrate):
    """The support can span two adjoining native edges with one long side."""
    a = substrate.reshape(-1,3)
    b = np.roll(substrate,-1,axis=1).reshape(-1,3)
    length2 = np.sum((a-b)**2,axis=1)
    for p,q in zip(anchors,anchors[1:]):
        valid = length2>1.
        for x in (p,q):
            pt = x-[0.,36.,0.]
            weight = np.sum((pt-a)*(b-a),axis=1)/np.maximum(1.,length2)
            dist = a+weight.clip(0.,1.)[:,None]*(b-a)-pt
            valid &= np.linalg.norm(dist,axis=1)<.01
        _check(valid.any(),'Unexpected backing below the native edge')


def _ribbon(anchors,spur,night):
    # Stop short of both walkable approaches. The raised lip is shared with
    # the native triangle. Recess the lower edge below the existing bank.
    a,b,c = anchors
    start,end = (.424,1.) if spur else (.18,.30)
    a,c = a+start*(b-a),b+end*(c-b)
    rail = np.vstack((np.linspace(a,b,6),np.linspace(b,c,7)[1:]))
    tangent = np.diff(rail,axis=0)
    tangent[:,1] = 0
    distance = np.linalg.norm(tangent,axis=1)
    direction = tangent/distance[:,None]
    away = np.cross(direction,[0.,1.,0.])
    out = np.vstack((away,away[-1]))+np.vstack((away[0],away))
    out /= np.linalg.norm(out,axis=1)[:,None]
    along = np.r_[0.,np.cumsum(distance)]
    # Slope the sides, with a narrow moss roll and a darker earthen toe.
    # The shallow east seam already has a lower skin. Use a smaller return.
    width = (36. if spur else 23.)*(1.+.12*field_noise(rail,154.))
    # Opaque material. Taper its projection into each host edge and grade
    # the tint into the backing instead of trying to fade it with alpha.
    t = np.clip(np.minimum(along/136., (along[-1]-along)/115.),0.,1.)
    fade = t*t*(3.-2.*t)
    # The far spur ends against the next native outcrop. Keep its full
    # depth there or a hard-to-see slit reopens at the far corner.
    entrance = np.clip(along/136.,0.,1.)
    width *= (.24+.76*entrance*entrance*(3.-2.*entrance)) if spur else (.38+.62*fade)
    down = rail[:,1]+75. if spur else np.full(len(rail),58.)
    depth = np.array([0.,.145,.52,1.])
    span = np.array([0.,.29,.68,1.])
    p = rail[:,None]+out[:,None]*(width[:,None]*span)[...,None]
    p[:,:,1] -= down[:,None]*depth
    raw = np.zeros((p.shape[0]*p.shape[1],32),'u1')
    raw[:,:12] = encode(p.reshape(-1,3),'<f4')
    v = xyz(raw)
    ids = np.arange(len(v)).reshape(p.shape[:2])
    root = ids[:-1,:-1].ravel()
    faces = (root[:,None,None]+np.array([[0,1,4],[4,1,5]])).reshape(-1,3)
    corners = v[faces]
    x,y,z = corners.transpose(1,0,2)
    normal = np.cross(y-x,z-x)
    normal /= np.linalg.norm(normal,axis=1)[:,None]
    _check((normal[:,1]>.04).all() and (normal[:,1]<.79).all(),'Unexpected return winding or slope')
    smooth = np.zeros_like(v)
    for i in range(3):
        np.add.at(smooth,faces[:,i],normal)
    smooth /= np.linalg.norm(smooth,axis=1)[:,None]
    raw[:,12:15] = np.rint(smooth*127.).astype('i1').view('u1')
    raw[:,15:20] = [255,73,73,73,127]
    uv = np.stack([np.repeat(along,4)/515.,(down[:,None]*depth).ravel()/345.],axis=1)
    raw[:,20:24] = raw[:,24:28] = encode(uv,'<f2')
    shade = (77.-26.*np.tile(depth,len(rail))+7.*field_noise(v,147.)+4.*field_noise(v,65.))
    shade = shade*np.repeat(.68+.32*fade,4)
    tint = np.array([.70,.79,.80] if night else [.93,1.,.89])
    raw[:,28:31] = np.rint(shade[:,None]*tint).clip(0,145).astype('u1')
    raw[:,31] = 255
    return raw,faces


def _probe(name,pixels,tri):
    eye,target = map(np.asarray,_CAMERA[name])
    f = target-eye
    f /= np.linalg.norm(f)
    right = np.cross(f,[0.,1.,0.])
    right /= np.linalg.norm(right)
    up = np.cross(right,f)
    out = []
    for x,y in pixels:
        ray = f+np.tan(np.deg2rad(25.))/216.*((x+.5-384.)*right+(216.-y-.5)*up)
        hit,front,depth = center_hits(tri,np.tile(eye,(len(tri),1)),np.tile(ray,(len(tri),1)),3000.)
        k = np.flatnonzero(hit & front)
        out.append(dict(pixel=[x,y],depth=round(float(depth[k].min()),3) if len(k) else None))
    return out


def _check_deck(tri,deck):
    from verify_cairn_camp import overlap
    near = deck[((deck.max(1)>=tri.min((0,1))-[1.,500.,1.]) &
                 (deck.min(1)<=tri.max((0,1))+[1.,500.,1.])).all(1)]
    for face in tri:
        for panel in near:
            _check(not len(overlap(face,panel)),'Return overlaps the walkable deck')


# (native edge, position along edge, inset toward face interior, height).
# Unequal gaps leave the near edge visible. No scatter into the central lane.
_SPRAYS = {
    'SpurRise': ((0,.51,16,47),(0,.60,34,60),(0,.66,8,36),(0,.91,18,53),
                 (1,.26,9,39),(1,.42,36,62),(1,.82,11,43)),
    'EastLip': ((0,.18,42,36),(0,.26,12,46),(0,.34,24,58),(0,.59,10,37),
                (0,.76,34,56),(0,.82,10,42),(1,.15,12,37)),
}


def _sprays(rail, ground, floor, deck, name, night):
    from fern_paths import foliage
    from landings import project
    roots, sizes = [],[]
    for edge,t,inset,height in _SPRAYS[name]:
        a,b = rail[edge:edge+2]
        # Match oriented edge and identify the native third corner.
        corners = [f[(i+2)%3] for i in range(3) for f in ground[
            (ground[:,i]==a).all(1)&(ground[:,(i+1)%3]==b).all(1)]]
        _check(len(corners)==1,'Unrecognized plant carrier')
        c = corners[0]
        inward = np.cross([0.,1.,0.],b-a)
        inward /= np.linalg.norm(inward)
        edge_pos = a+t*(b-a)
        u = inset/((c-edge_pos)@inward)
        _check(0.<u<1.,'Spray escaped the shelf')
        roots.append((1.-u)*edge_pos+u*c)
        sizes.append(height)
    roots = np.array(roots)
    def close(tri):
        return tri[((tri.max(1)>=roots.min(0)-[130.,200.,130.]) &
                    (tri.min(1)<=roots.max(0)+[130.,200.,130.])).all(1)]
    error = np.abs(project(roots[:,[0,2]],close(floor),roots[:,1],12.)-roots[:,1])
    _check(np.max(error)<1.5,'Unexpected native ground at a fern root')
    # Bound each pair of crossed cards by a horizontal disc. A separate
    # point-in-deck test excludes roots inside a panel, even at a turn.
    lane = close(deck)
    _check(len(lane)>0,'No nearby deck')
    a = lane[:,:,[0,2]].reshape(-1,2)
    d = np.roll(lane,-1,axis=1)[:,:,[0,2]].reshape(-1,2)-a
    p = roots[:,None,[0,2]]-a[None]
    t = (p*d).sum(2)/(d*d).sum(1)
    gap = np.linalg.norm(p-t.clip(0,1)[:,:,None]*d,axis=2).min(1)-np.array(sizes)*.67
    _check(np.min(gap)>4 and not np.isfinite(project(roots[:,[0,2]],lane,roots[:,1],500.)).any(),
           'Fern extends onto walking deck')
    _,raw,faces = foliage(roots,night)
    v = xyz(raw).reshape(2,len(roots),4,3)
    h = np.ptp(v[:,:,:,1],axis=2)
    v = roots[None,:,None]+(v-roots[None,:,None])*(np.array(sizes)[None,:]/h)[:,:,None,None]
    raw[:,:12] = encode(v.reshape(-1,3),'<f4')
    raw[:,20:23] = np.rint(raw[:,20:23]*(.84 if night else .92))
    return raw,faces,dict(sprays=len(roots),height_range=[min(sizes),max(sizes)],
                          native_ground_error=round(float(error.max()),4),
                          deck_clearance=round(float(gap.min()),4))


def layers(m,originals,night):
    from field import mod,origins,point,surface
    first = 72 if night else 63
    template = m['mesh_list'][PALETTE['bank'][int(night)]]
    _check((template['stride'],template['alpha'],template['fmt'])==(32,0,0x926fd032),
           'Unexpected native bank material')
    native = mod.parse(originals[6])
    ground = np.concatenate([strip_faces(native,q) for q in native['mesh_list']
                             if q['alpha']==0 and q['numIndices']>=3])+origins[6]
    substrate = strip_faces(m,m['mesh_list'][first+18])
    deck = strip_faces(m,m['mesh_list'][first])
    floor = point(surface(6,'g00')[0],6)
    chunks,indices = [],[]
    sprays,leaves = [],[]
    report = dict(material=m['material_names'][template['material']],
                  template=PALETTE['bank'][int(night)],surfaces={})
    for name,points in [('SpurRise',_SPUR),('EastLip',_EAST)]:
        rail = _edges(ground,points)
        _carrier(rail,substrate)
        raw,faces = _ribbon(rail,name=='SpurRise',night)
        tri = xyz(raw)[faces]
        _check_deck(tri,deck)
        pixels = [(482,180),(551,170)] if name=='SpurRise' else [(260,206),(332,192),(359,190)]
        stats = dict(vertices=len(raw),triangles=len(faces),
                     min=tri.min((0,1)).round(3).tolist(),max=tri.max((0,1)).round(3).tolist(),
                     probes=_probe(name,pixels,tri))
        _check(all(hit['depth'] is not None for hit in stats['probes']),'Uncovered return')
        cards,ids,stats['ferns'] = _sprays(rail,ground,floor,deck,name,night)
        leaves.append(ids+sum(map(len,sprays)))
        sprays.append(cards)
        report['surfaces'][name] = stats
        indices.append(faces+sum(map(len,chunks)))
        chunks.append(raw)
    vb,ib = np.concatenate(chunks),np.concatenate(indices)
    _check(0<=ib.min() and ib.max()<len(vb)<65535,'Invalid return index range')
    return [('bank',vb,ib.astype('<u2')),
            ('bush',np.concatenate(sprays),np.concatenate(leaves).astype('<u2'))],report
