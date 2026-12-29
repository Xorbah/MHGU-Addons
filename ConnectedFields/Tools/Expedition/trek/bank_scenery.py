"""Match the visible Trek 16 bank and its fern overlay to bank_collision.py.

Input is the unmodified Trek 16 scenery and ground. Only the Area 1 model
containing the connected trail is updated. The native Area 2 model is kept.
"""
import argparse
import json
from pathlib import Path
import struct
import sys
import zlib

import numpy as np

import bank_collision as bc
import chase_floor as c
import rim_scenery as rs
import trek_scenery as ts
import wedge_scenery as ws
from trek_collision import digest, require

SOURCE = "18fb1c7aeeea251d8344bd8f3ce8b878faa846bf3a655691462b855fc96d83f3"
MODEL = "35e2ea671fd8b62f82b7c81392b40594232c6161681f7e83a4eb29fe8ac72858"


def _old_leaves(model, slot, face):
    _, p, ix = ws.raw_data(model,slot)
    tris = p[ix]-[0.,2.2,0.]
    selection = [i for i,t in enumerate(tris) if c.area(*t)>.001 and rs.inside(t.mean(0),face)
                 and all(abs(c.at(face,x,z)-y)<.001 for x,y,z in t)]
    require(len(selection)==64, "Unexpected bank overlay")
    return selection


def _retire(blob, m, remove):
    # Use raw strip indices. Obsolete triangles from earlier builds still
    # occupy their original index words as degenerate restart strips.
    body = bytearray(blob)
    changed = []
    for slot, faces in remove.items():
        q = m["mesh_list"][slot]
        _, _, ix = ws.raw_data(m,slot)
        for i in faces:
            start = q["indexStart"]+4*i
            offset = m["offsets"]["ib"]+2*start
            row = struct.unpack_from("<3H",body,offset)
            require(len(set(row))==3 and row==tuple(ix[i]+q["vertexStart"]), "Wrong strip selection")
            struct.pack_into("<H",body,offset+2,row[0])
            changed.append(start+1)
    old = np.frombuffer(m["ib"],"<u2")
    after = np.frombuffer(body,"<u2",len(old),m["offsets"]["ib"])
    require(np.array_equal(np.flatnonzero(after!=old),sorted(changed)) and
            np.array_equal(after[changed],old[np.asarray(changed)-1]), "Unexpected index change")
    return bytes(body)


def _skin(moved, original):
    points = moved.reshape(-1,3)
    normals = np.cross(moved[:,1]-moved[:,0],moved[:,2]-moved[:,0])
    normals /= np.linalg.norm(normals,axis=1)[:,None]
    avg = np.asarray([normals[(moved==p).all(2).any(1)].sum(0) for p in points])
    avg /= np.linalg.norm(avg,axis=1)[:,None]
    light = .61*(91+12*ts.noise(points,715)+7*ts.noise(points,187))
    raw = ts.rows(points,avg,ts.floor_uv(points,489.,.31),light,255)
    for i,p in enumerate(points):
        if tuple(p) in original:
            raw[i] = original[tuple(p)]  # retain all perimeter attributes
    return raw,np.arange(len(points)).reshape(-1,3)


def patch(blob, shape):
    import mod
    require(digest(blob)==MODEL and ts.geometry_pin(shape)==bc.SHAPE, "Unexpected bank model or geometry")
    m = mod.parse(blob)
    require(m["meshes"]==137, "Unexpected Trek 16 mesh count")
    source,p,ix = ws.raw_data(m,132)
    base = p[ix]
    west,w,wi = ws.raw_data(m,135)
    original = np.asarray([base[24],w[wi[0]]])
    moved = np.asarray(shape["shoulder"],float)[list(bc.REPLACEMENTS)]
    old, new = original.tolist(),moved.tolist()
    require(ws.coverage(old,new)<.001 and ws.coverage(new,old)<.001, "Changed opaque footprint")
    attrs = {tuple(x):record for idx,points,raw in ((ix[24],p,source),(wi[0],w,west))
             for x,record in zip(points[idx],raw[idx])}
    require(len(attrs)==4, "Missing original boundary")
    remove = {132:[24],135:[0],134:_old_leaves(m,134,old[0]),136:_old_leaves(m,136,old[1])}
    # Reconstruct the edge landmarks required by the original fern function.
    # The retained E and D lie on unchanged faces. The wedge split added one
    # raw strip, so the toe and upper perimeter now end on 31, 33 and 34.
    landmarks = base.copy()
    landmarks[26,1] = base[29,2]
    landmarks[30] = base[31]
    landmarks[32:34] = base[33:35]
    batches = [(132,*_skin(moved,attrs)), (134,*rs.fronds(moved,landmarks))]
    # Slot 135 still has one face per raw strip and can use the generic
    # append helper directly. Older slots use raw ordinals above.
    body = _retire(blob,m,{k:v for k,v in remove.items() if k!=135})
    out, after = rs.append(body,{135:remove[135]},batches)
    def tris(slot):
        _,points,ids = ws.raw_data(after,slot)
        return points[ids]
    skin,projected = tris(137),tris(138)-[0.,2.2,0.]
    require(np.array_equal(skin,moved), "Bank and collision disagree")
    # The unchanged eight original faces plus six replacements constitute
    # the entire face-for-face collision match, including the old taper.
    ramp = np.concatenate([skin[:2],tris(135)[1:2],tris(132)[27:30],tris(135)[2:6],skin[2:]])
    require(np.array_equal(ramp,shape["shoulder"]) and np.array_equal(tris(132)[:24],shape["retained"]),
            "A retained support was moved")
    require(np.array_equal(tris(132)[30:35],base[30:35]), "Trek 16 wedge changed")
    err = max(min(max(abs(c.at(t,x,z)-y) for x,y,z in f)
                  for t in skin if rs.inside(f.mean(0),t)) for f in projected)
    require(err<.001, "New foliage floats above the bank")
    for slot,ids in remove.items():
        _,old_xyz,old_idx = ws.raw_data(m,slot)
        _,xyz,new_idx = ws.raw_data(after,slot)
        require(np.array_equal(xyz,old_xyz) and
                np.array_equal(np.delete(new_idx,ids,0),np.delete(old_idx,ids,0)) and
                np.array_equal(new_idx[ids,0],new_idx[ids,1]), "Unrelated raw strip changed")
    return out,dict(original=MODEL,model=digest(out),changed_faces=[24,0],changed_slots=[132,135],
                    removed_detail=128,added_detail=len(projected),peak_projection_error=float(err),
                    matched_surfaces=len(ramp),unchanged_wedge=True,retained_deck=len(shape["retained"]))


def candidate(source, collision):
    require(__debug__, "Run without -O")
    shape = bc.geometry(collision)
    raw = Path(source).read_bytes()
    require(digest(raw)==SOURCE, "Expected original Trek 16 a01.arc")
    directory = ws.directory(raw)
    slot, = [i for i,(name,kind,_,_) in enumerate(directory)
             if kind==ts.MOD and name.endswith("m01a01n")]
    blob, proof = patch(zlib.decompress(directory[slot][3]),shape)
    result = ts.container(raw,slot,blob)
    check = ws.directory(result)
    require(len(check)==len(directory) and [i for i,(a,b) in enumerate(zip(directory,check))
            if a!=b]==[slot] and check[slot][:2]==directory[slot][:2] and
            check[slot][2]&0x1fffffff==len(blob) and zlib.decompress(check[slot][3])==blob,
            "Unexpected archive change")
    return result,dict(source=SOURCE,collision=bc.SOURCE,geometry=bc.SHAPE,archive=digest(result),
                       records=len(check),changed=[check[slot][0]],unchanged_compressed=len(check)-1,
                       coverage=proof)


def build(source, collision, output):
    output = Path(output)
    require(output.resolve() not in (Path(source).resolve(),Path(collision).resolve()),"Use a new output")
    data, report = candidate(source,collision)
    output.parent.mkdir(parents=True,exist_ok=True)
    if not output.exists():
        with output.open("xb") as f:
            f.write(data)
    require(output.read_bytes()==data, "Refusing to overwrite a different archive")
    return report


def verify(source, collision, output):
    data, report = candidate(source,collision)
    require(Path(output).read_bytes()==data, "Unexpected bank scenery")
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenery",type=Path,required=True)
    parser.add_argument("--collision",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--tools",type=Path)
    parser.add_argument("--verify-only",action="store_true")
    args = parser.parse_args()
    if args.tools:
        sys.path.insert(0,str(args.tools.resolve()))
    report = (verify if args.verify_only else build)(args.scenery,args.collision,args.output)
    print(json.dumps(report,indent=2,allow_nan=False))
