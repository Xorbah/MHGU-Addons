"""Reshape the two matching packed floor records at the western Area 6 gate."""
from hashlib import sha256
from pathlib import Path
import struct
import zlib

import numpy as np

MAP = Path('mods/Connected Frontier/romfs/nativeNX/loc/arc/stage/map_com/m01.arc')
BEFORE = '9742d1f57a011b392f408067a20bf93900d66c089894a179b897d2d19e1f56fc'
FLOOR = 'e4fbdc1575946b37f6ac96c043675b5f83ab2e868ffec0836956a000e21debfa'
NAME = rb'stage\m01d\m01a01d\collision\m01a01d-a-g00'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def reshape(data, grade):
    from field import sbc
    require(sha256(data).hexdigest()==FLOOR, 'Wrong pre-grade floor')
    model = sbc.parse(data)
    require(sbc.write_gu(model)==data and len(model['parts'])==model['bvh']['nodes']==1,
            'Unexpected floor layout')
    n = model['nB']
    require(model['parts'][0]['pairs']==(0,n,0,n,0,model['nC']), 'Expected one indexed part')
    initial = np.frombuffer(model['verts'],'<f4').reshape(-1,4)
    v = initial.copy()
    v[:,:3] = grade(initial[:,:3].astype(float))
    moved = np.flatnonzero(v[:,1]!=initial[:,1])
    require(0<len(moved)<500 and np.array_equal(v[:,[0,2,3]],initial[:,[0,2,3]]),
            'Unexpected grade footprint')
    require(np.isfinite(v).all() and np.all(np.abs(v[moved,1]-initial[moved,1])<180)
            and np.all(np.abs(initial[moved,:3]-[7100,-50,-14600])<[1600,450,1600]),
            'Height changes outside western entrance')
    # A single broad-phase leaf encloses the entire field. All extrema, XZ
    # bounds and existing horizontal grid memberships must remain identical.
    require(np.array_equal(v.min(0),initial.min(0)) and np.array_equal(v.max(0),initial.max(0)),
            'A new part boundary would be required')
    records = bytearray(model['tris'])
    indices = np.frombuffer(records,'<u2').reshape(-1,16)[:,6:9]
    normals = np.frombuffer(records,'<f4').reshape(-1,8)[:,:3]
    change = np.isin(indices,moved).any(1)
    a,b,c = np.transpose(v[indices[change],:3].astype(float),(1,0,2))
    cross = np.cross(b-a,c-a)
    length = np.linalg.norm(cross,axis=1)
    require(np.all(length>1.e-5) and np.all(np.sign(cross[:,1])==np.sign(normals[change,1])),
            'Degenerate or reversed floor face')
    normals[change] = cross/length[:,None]
    model['tris'] = bytes(records)
    model['verts'] = v.tobytes()
    previous = model['aabb']
    model['aabb'] = sbc.build_aabbs(model)
    # Per-polygon bounds contain min XYZ, polygon id and max XYZ.
    before,after = [np.frombuffer(x,'<u4').reshape(-1,7) for x in (previous,model['aabb'])]
    require(np.array_equal(before[:,[0,2,3,4,6]],after[:,[0,2,3,4,6]]), 'Grid bounds changed')
    # At the mouth of this trail the two clipped native edges meet just
    # beyond the last trail cross-section. Bridge the short triangular gap
    # using welded indices on the same plane and the adjoining trail material.
    deck,bank = 20457,8403
    toe,heel = indices[deck,:2]
    peak = indices[bank,0]
    require((heel,toe,peak)==(1394,1426,1419),'Unrecognized terminal edge')
    a,b,c = v[[heel,toe,peak],:3].astype(float)
    normal = np.cross(b-a,c-a)
    normal /= np.linalg.norm(normal)
    require(normal[1]>.997 and np.max(np.abs(normal-normals[deck]))<1.e-5,
            'Bridge must be coplanar with the final panel')
    model['tris'] += struct.pack('<3f3H',*normal,heel,toe,peak) + bytes(records[deck*32+18:deck*32+32])
    model['polys'] += struct.pack('<H',n) + model['polys'][10*deck+2:10*deck+10]
    model['nA'] = model['nB'] = n+1
    model['parts'][0]['pairs'] = (0,n+1,0,n+1,0,model['nC'])
    model['aabb'] = sbc.build_aabbs(model)
    grid, = model['grids']
    model['grids'] = [sbc.build_grid(model,0,grid['nx'],grid['nz'])]
    model['gridmem'] = sbc.grid_mem(model)
    packed = sbc.write_gu(model)
    check = sbc.parse(packed)
    require(sbc.write_gu(check)==packed and check==model, 'Floor failed round trip')
    return packed,dict(bridge_faces=1,vertices=len(moved),faces=int(change.sum()),
                       max_shift=round(float(np.max(abs(v[:,1]-initial[:,1]))),4),
                       min_normal_y=round(float(normals[change,1].min()),5),
                       bounds=int(np.any(before!=after,axis=1).sum()))


def records(data):
    magic,version,n,zero = struct.unpack_from('<4sHHI',data)
    require((magic,version,n,zero)==(b'ARC\0',17,528,0),'Wrong field archive')
    rows = list(struct.iter_unpack('<64s4I',data[12:12+80*n]))
    require(rows[0][4]==65536 and not any(data[12+n*80:65536]) and rows[-1][4]+rows[-1][2]==len(data)
            and all(a[4]+a[2]==b[4] for a,b in zip(rows,rows[1:])), 'Unexpected archive alignment')
    return rows


def patch(data):
    require(sha256(data).hexdigest()==BEFORE,'Expected the unaltered Verdant collision archive')
    from field import sbc
    from sylvan_west import grade
    rows = records(data)
    bodies = [data[pos:pos+size] for _,_,size,_,pos in rows]
    hits = [i for i,(name,t,*_) in enumerate(rows)
            if t==sbc.T_SBC and name.rstrip(b'\0') in (NAME,NAME+b'-shell')]
    require(len(hits)==2 and bodies[hits[0]]==bodies[hits[1]],'Normal and shell floors disagree')
    floor,measures = reshape(zlib.decompress(bodies[hits[0]]),grade)
    encoded = zlib.compress(floor,9)
    header = bytearray(data[:rows[0][4]])
    offset = len(header)
    for i,row in enumerate(rows):
        if i in hits:
            bodies[i] = encoded
            struct.pack_into('<II',header,12+80*i+68,len(encoded),(row[3]&0xe0000000)|len(floor))
        struct.pack_into('<I',header,12+80*i+76,offset)
        offset += len(bodies[i])
    out = bytes(header)+b''.join(bodies)
    for i,(old,new) in enumerate(zip(rows,records(out),strict=True)):
        start = new[4]
        blob = out[start:start+new[2]]
        if i in hits:
            require(old[:2]==new[:2] and zlib.decompress(blob)==floor,'Missing floor')
        else:
            require(old[:4]==new[:4] and blob==data[old[4]:old[4]+old[2]], 'Non-floor record changed')
    measures.update(unchanged=len(rows)-2,source=BEFORE,sha256=sha256(out).hexdigest(),
                    floor_sha256=sha256(floor).hexdigest())
    return out,measures
