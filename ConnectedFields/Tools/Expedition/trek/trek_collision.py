"""Stage and verify the Area 2 chase shoulder on the pinned Cedar archive.

Use beside chase_floor.py and travel_floor.py. Only the ground and matching
shell are replaced. Unaffected compressed data is copied without recompression.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import zlib

import numpy as np
import chase_floor as c

CEDAR="fd20893e618a3961876d8a1f6c4ecb7e415331ddd8088b454fa2dda1304fa6bb"
ORIGINAL="9cb7ca6b56a4e73dcc18400b8989fbf0345494f3ab70c5bebcabf4d08dff6699"
GROUND=r"stage\m01d\m01a01d\collision\m01a01d-a-g00"
SLOTS=(20313,20314,20315,20316,20317)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def _read(source):
    if not __debug__:
        raise RuntimeError("Run without -O for all converter and profile checks.")
    import arcpack,sbc
    raw=Path(source).read_bytes()
    require(digest(raw)==CEDAR,"Expected original Cedar m01.arc")
    version,rows=arcpack.read(raw)
    slots=[i for i,(n,k,b) in enumerate(rows) if k==sbc.T_SBC and n in (GROUND,GROUND+"-shell")]
    require(version==17 and slots==[1,25] and len(rows)==528,"Unexpected collision entry table")
    blob=rows[1][2]
    require(blob==rows[25][2] and digest(blob)==ORIGINAL,"Original ground and shell mismatch")
    g=sbc.parse(blob)
    require(g["nA"]==g["nB"]==22785 and g["nC"]==15432 and g["nG"]==151 and
            g["parts"][0]["pairs"]==(0,22785,0,22785,0,15432) and len(g["parts"])==1 and
            g["bvh"]["nodes"]==1 and sbc.write_gu(g)==blob,"Ground format changed")
    return raw,rows,g


def _triangles(g):
    vertices=np.frombuffer(g["verts"],"<f4").reshape(-1,4)[:,:3].astype(float)
    indices=np.frombuffer(g["tris"],"<u2").reshape(-1,16)[:,6:9]
    require(indices.max()<len(vertices),"Triangle index outside vertex buffer")
    return vertices[indices]


def _surface(g):
    tri=_triangles(g)
    active=np.flatnonzero(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,1]>.0001)
    require(tuple(active[list(c.DECK)])==SLOTS,"Unexpected upward ground mapping")
    return [tuple(map(tuple,q)) for q in tri[active].tolist()]


def _profile(t):
    old,strip=c.prototype(t)
    # The old deck's E-G edge changes slope at H. Insert the retained
    # vertex on both sides instead of running a straight chord above it.
    a,g,e=strip[3]
    h=old[10][2]
    require(abs(c.area(g,e,h))<.001 and c.area(a,g,h)>0 and c.area(a,h,e)>0,
            "Unexpected crossing with the old deck diagonal")
    strip[3]=(a,g,h)
    strip.append((a,h,e))
    return old,strip


def _geometry(t):
    old,strip=_profile(t)
    return dict(shoulder=list(map(c.f32,strip)),retained=list(map(c.f32,old)),
                ground={str(i):t[i] for i in (2610,2612,2984,2989,3016,3404,3418,3493,*c.DECK)})


def geometry(source):
    """Float32 triangle positions shared by the visual and collision producers."""
    return _geometry(_surface(_read(source)[2]))


def _replace(g,profile):
    import sbc
    new=copy.deepcopy(g)
    vv,tt,pp=map(bytearray,(g["verts"],g["tris"],g["polys"]))
    ids={bytes(vv[i:i+12]):i//16 for i in range(0,len(vv),16)}
    def index(v):
        key=struct.pack("<3f",*v)
        if key not in ids:
            ids[key]=len(vv)//16
            vv.extend(key+bytes(4))
        return ids[key]
    attr={bytes(tt[32*i+18:32*i+32]) for i in SLOTS}
    require(len(attr)==1,"Shoulder crossed multiple collision groups")
    tail=attr.pop()
    group=struct.unpack_from("<H",tail)[0]
    require(group==18 and all(pp[i*10:(i+1)*10]==struct.pack("<5H",i,65535,65535,65535,group)
                              for i in SLOTS),"Ground material changed")
    for j,q in enumerate(profile["retained"]+profile["shoulder"]):
        a,b,d=np.asarray(q,dtype=float)
        n=np.cross(b-a,d-a)
        require(n[1]>.001,"Inverted or collapsed triangle")
        n/=np.linalg.norm(n)
        tri=struct.pack("<3f3H",*n,*map(index,q))+tail
        if j<len(SLOTS):
            i=SLOTS[j]
            tt[32*i:32*i+32]=tri
        else:
            i=len(tt)//32
            tt.extend(tri)
            pp.extend(struct.pack("<5H",i,65535,65535,65535,group))
    n,nv=len(tt)//32,len(vv)//16
    require(n==g["nA"]+25 and max(n,nv)<65535,"Unexpected face budget")
    new.update(tris=bytes(tt),verts=bytes(vv),polys=bytes(pp),nA=n,nB=n,nC=nv)
    new["parts"][0]["pairs"]=(0,n,0,n,0,nv)
    # There is a single part. Its bounds and existing BVHC masks stay
    # valid because every inserted point lies within the old bounds.
    new["aabb"]=sbc.build_aabbs(new)
    grid=g["grids"][0]
    new["grids"]=[sbc.build_grid(new,0,grid["nx"],grid["nz"])]
    return sbc.write_gu(new)


def _container(raw,ground):
    count=struct.unpack_from("<H",raw,6)[0]
    start=struct.unpack_from("<I",raw,12+76)[0]
    result=bytearray(raw[:start])
    stream=zlib.compress(ground,9)
    end=start
    for i in range(count):
        record=12+i*80+68
        size,flags,offset=struct.unpack_from("<3I",raw,record)
        require(offset==end and flags>>29==2,"Noncontiguous or non-GU archive")
        end=offset+size
        data=raw[offset:end]
        if i in (1,25):
            data=stream
            flags=(flags&0xe0000000)|len(ground)
        struct.pack_into("<3I",result,record,len(data),flags,len(result))
        result.extend(data)
    require(end==len(raw),"Unexpected trailing data")
    return bytes(result)


def _compare_streams(original,updated):
    """Check the untouched compressed bytes, including the directory padding."""
    start=struct.unpack_from("<I",original,12+76)[0]
    count=struct.unpack_from("<H",original,6)[0]
    require(updated[:12]==original[:12] and
            updated[12+count*80:start]==original[12+count*80:start],"Changed archive header")
    cursor=start
    same=0
    for i in range(count):
        entry=12+80*i
        require(original[entry:entry+68]==updated[entry:entry+68],"Directory record changed")
        n,flags,offset=struct.unpack_from("<3I",original,entry+68)
        new,tag,pos=struct.unpack_from("<3I",updated,entry+68)
        require(pos==cursor and (tag>>29)==(flags>>29),"Invalid archive offsets or flags")
        cursor+=new
        if i in (1,25):
            continue
        require((n,flags)==(new,tag) and original[offset:offset+n]==updated[pos:cursor],
                "Unexpected compressed record change at "+str(i))
        same+=1
    require(cursor==len(updated),"Unaccounted packed bytes")
    return same


def _check_tables(before,after,blob,profile):
    import sbc
    require(sbc.write_gu(after)==blob and sbc.grid_mem(after)==after["gridmem"],"SBC round trip")
    require(all(after[k]==before[k] for k in ("bbox","groups","bvh","nG","ver")),
            "Bounds, groups or BVHC changed")
    n,nv=after["nA"],after["nC"]
    require(n==after["nB"]==before["nB"]+25 and
            after["parts"]==[dict(before["parts"][0],pairs=(0,n,0,n,0,nv))],"Part accounting")
    require(after["verts"].startswith(before["verts"]) and after["polys"].startswith(before["polys"]),
            "Original vertices or polygon indices changed")
    for k,stride in (("tris",32),("aabb",28)):
        i,j=SLOTS[0]*stride,(SLOTS[-1]+1)*stride
        require(after[k][:i]==before[k][:i] and after[k][j:len(before[k])]==before[k][j:],
                "Unrelated triangle changed")
    grid=before["grids"][0]
    require(after["aabb"]==sbc.build_aabbs(after) and
            after["grids"]==[sbc.build_grid(after,0,grid["nx"],grid["nz"])],"Acceleration tables")
    v=np.frombuffer(after["verts"],"<f4").reshape(-1,4)
    bounds=np.frombuffer(before["bbox"],"<f4").reshape(2,4)
    require(np.all(v>=bounds[0]) and np.all(v<=bounds[1]),"Vertex outside old part bounds")
    tri=_triangles(after)
    slots=list(SLOTS)+list(range(before["nB"],n))
    require(np.array_equal(tri[slots],profile["retained"]+profile["shoulder"]),"Packed geometry mismatch")
    for i in slots:
        pos=32*i
        require(after["tris"][pos+18:pos+32]==before["tris"][32*SLOTS[0]+18:32*SLOTS[0]+32] and
                struct.unpack_from("<5H",after["polys"],10*i)==(i,65535,65535,65535,18),
                "New collision material or masks changed")
        a,b,c0=tri[i]
        normal=np.cross(b-a,c0-a)
        require(normal[1]>0 and np.max(abs(normal/np.linalg.norm(normal)-
                struct.unpack_from("<3f",after["tris"],pos)))<1.e-6,"Invalid new triangle normal")
    return dict(before=[before["nA"],before["nC"]],after=[n,nv],replaced=list(SLOTS),
                unchanged_triangles=before["nB"]-len(SLOTS),new_polygons=n-before["nA"],
                group=18,grid=[grid["nx"],grid["nz"]],references=after["grids"][0]["n"],
                grid_memory=after["gridmem"],bvh_nodes=after["bvh"]["nodes"])


def _proof(t,after):
    # Re-read the generated float32 records from SBC, not the input profile.
    region=[q for i,q in enumerate(t) if i not in c.DECK and
            max(p[0] for p in q)>=10250 and min(p[0] for p in q)<=11200 and
            max(p[2] for p in q)>=2260 and min(p[2] for p in q)<=3350]
    staged=[after[i] for i in c.DECK]+after[len(t):]
    require(len(staged)==30 and len(after)==len(t)+25,"Unexpected support count")
    retained,strip=staged[:24],staged[24:]
    before=region+[t[i] for i in c.DECK]
    now=region+staged
    tests=c.controls(t,before,retained,strip,region)
    grades=[math.hypot(*c.plane(face)[:2]) for face in strip]
    require(max(grades)<.45,"Shoulder slope exceeded limit")
    def trace(faces):
        samples=[c.heights(faces,x,z) for x,y,z in
                 (c.blend(*c.OBSERVED,i/160) for i in range(161))]
        require(all(samples),"Gap on the observed chase line")
        return dict(poses=[samples[0],samples[-1]],rise=round(max(samples[-1])-max(samples[0]),5),
                    worst_substep=round(max(abs(max(u)-max(v)) for u,v in zip(samples,samples[1:])),5),
                    multiple=sum(len(row)>1 for row in samples))
    original,changed=trace(before),trace(now)
    require(original["rise"]>41 and changed["multiple"]==0 and 0<changed["rise"]<6 and
            changed["worst_substep"]<.25,"Chase discontinuity")
    a,g,h=strip[3]
    require(strip[5][:2]==(a,h) and all(p in set(v for tri in retained for v in tri)
                                       for p in (g,h,strip[5][2])),"Open shoulder stitch")
    return dict(observed_frames=[14426,14427],before=original,after=changed,
                grades=grades,controls=tests)


def verify(source,output):
    import arcpack,sbc
    original,rows,g=_read(source)
    t=_surface(g)
    profile=_geometry(t)
    raw=Path(output).read_bytes()
    unchanged=_compare_streams(original,raw)
    ver,changed=arcpack.read(raw)
    require(ver==17 and len(rows)==len(changed) and
            [i for i,(a,b) in enumerate(zip(rows,changed)) if a!=b]==[1,25],"Unexpected ARC changes")
    require(all(a[:2]==b[:2] for a,b in zip(rows,changed)) and changed[1][2]==changed[25][2],
            "File ordering, types or shell mismatch")
    blob=changed[1][2]
    after=sbc.parse(blob)
    tables=_check_tables(g,after,blob,profile)
    proof=_proof(t,_surface(after))
    return dict(source=CEDAR,archive=digest(raw),ground=digest(blob),records=len(rows),
                unchanged_compressed=unchanged,
                changed=[GROUND,GROUND+"-shell"],tables=tables,geometry=proof)


def build(source,output):
    source=Path(source)
    output=Path(output)
    require(output.resolve()!=source.resolve(),"Use a new staging file")
    raw,rows,g=_read(source)
    data=_container(raw,_replace(g,_geometry(_surface(g))))
    output.parent.mkdir(exist_ok=True,parents=True)
    if output.exists():
        require(output.read_bytes()==data,"Refusing to overwrite a different archive")
    else:
        with output.open("xb") as f:
            f.write(data)
    return verify(source,output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collision",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--tools",type=Path)
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args()
    if args.tools:sys.path.insert(0,str(args.tools.resolve()))
    print(json.dumps((verify if args.verify_only else build)(args.collision,args.output),
                     indent=2,allow_nan=False))
