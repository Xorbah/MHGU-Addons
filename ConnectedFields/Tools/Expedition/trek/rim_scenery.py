"""Reproduce the updated Area 2 night slope and native turf from original Trek13.

Use beside trek_scenery.py, rim_collision.py and the other portable trek tools.
Inputs are the unmodified Trek13 a01.arc and m01.arc. The only output is a
new, explicitly named scenery archive. Never read profiles or game memory.
"""
import argparse
from pathlib import Path
import json
import sys
import math
import struct

import numpy as np

import chase_floor as c
from chase_scene import decode, residual
import trek_scenery as ts

SCENE='0a08c64f9593e98694c59f138be8dc0cfc8a5262465d081bd4ba9c5e02930611'
COLLISION='2a085f768bea96e6069bfacdbd8362ff9a658afd428a42792dfac56959f93aa6'
ROOM1='caf2742bf07bae4e9284a9e314a1f0aae32286cc10bc3acc3f821757d59b00a6'
PROFILE='0c507955f43ffd93dfed7891829b056e7200f42b7aa646510d6ecc07de860214'
ORIGIN=np.array([15000.,-80.,4350.])
POSES=((10477.83,39.56,3061.06),(10583.93,45.50,3077.99),(10689.74,55.46,3094.87))
REPLACE=(1,2,6,7,8,9)


def check(value,reason):
    if not value:
        raise ValueError('Rim scenery: '+reason)


def mesh(m,slot):
    return decode(m,m['mesh_list'][slot])


def append(blob,remove,batches):
    """Retire individual restart strips, then append batches using existing shaders."""
    import mod
    m=mod.parse(blob)
    off=m['offsets']
    n=m['meshes']
    check(m['envCount']==n and m['groups']==1 and m['version']==0xd4,'unsupported model')
    header=bytearray(blob[:off['meshes']])
    desc=bytearray(blob[off['meshes']:m['envelopes_off']])
    env=bytearray(blob[m['envelopes_off']:off['vb']])
    vb,ib=bytearray(m['vb']),bytearray(m['ib'])
    changes=[]
    for slot,faces in remove.items():
        q=m['mesh_list'][slot]
        _,_,ix=mesh(m,slot)
        check(q['numIndices']==4*len(ix)-1,'expected independent strips')
        for i in faces:
            word=q['indexStart']+4*int(i)
            original=struct.unpack_from('<3H',ib,2*word)
            check(tuple(ix[i]+q['vertexStart'])==original and original[0]!=original[1],
                  'unexpected original indices')
            struct.pack_into('<H',ib,2*word+2,original[0])
            changes.append(word+1)
    added=0
    for slot,raw,ix in batches:
        q=m['mesh_list'][slot]
        count=len(raw)
        check(raw.shape==(count,q['stride']) and 0<count<65535 and 0<=ix.min()<=ix.max()<count,
              'bad new batch dimensions')
        ids=np.full((len(ix),4),65535,'<u2')
        ids[:,:3]=ix
        part=bytearray(q['raw'])
        struct.pack_into('<H',part,2,count)
        struct.pack_into('<II',part,12,0,len(vb))
        struct.pack_into('<III',part,24,len(ib)//2,ids.size-1,0)
        struct.pack_into('<HHH',part,38,len(desc)//48+1,0,count-1)
        desc+=part
        p=raw[:,:12].copy().view('<f4').astype(float)
        lo,hi=p.min(0),p.max(0)
        mid=((hi+lo)*.5).astype('<f4').astype(float)
        radius=np.linalg.norm(np.maximum(hi-mid,mid-lo))+.02
        env+=struct.pack('<I12x4f8f16f4f',255,*mid,radius,*lo,0,*hi,0,*np.eye(4).ravel(),*((hi-lo)*.5),0)
        vb+=raw.tobytes()
        ib+=ids.tobytes()
        added+=count
    count=n+len(batches)
    va=len(header)+len(desc)+len(env)
    ia=va+len(vb)
    struct.pack_into('<H',header,8,count)
    struct.pack_into('<II',header,12,m['vertices']+added,len(ib)//2)
    struct.pack_into('<I',header,24,len(vb))
    struct.pack_into('<III',header,52,va,ia,ia+len(ib))
    struct.pack_into('<I',header,128,count)
    out=bytes(header+desc+env+vb+ib+blob[m['dataEnd']:])
    after=mod.parse(out)
    old_words=np.frombuffer(m['ib'],'<u2')
    new_words=np.frombuffer(after['ib'],'<u2')[:len(old_words)]
    check(after['mesh_list'][:n]==m['mesh_list'] and after['vb'].startswith(m['vb'])
          and np.array_equal(np.flatnonzero(old_words!=new_words),sorted(changes))
          and np.array_equal(new_words[changes],old_words[np.array(changes)-1])
          and after['materials']==m['materials'] and after['aabb']==m['aabb']
          and after['meshes']==after['envCount']==count and after['vertices']==m['vertices']+added
          and out[after['envelopes_off']:after['envelopes_off']+144*n]==blob[m['envelopes_off']:off['vb']]
          and out[after['dataEnd']:]==blob[m['dataEnd']:],'unrelated model data changed')
    for slot,selection in remove.items():
        _,_,before=mesh(m,slot)
        _,_,rest=mesh(after,slot)
        check(np.array_equal(np.delete(before,selection,axis=0),rest),'unexpected strip changed')
    for i,(slot,original,indices) in enumerate(batches,n):
        raw,p,ix=mesh(after,i)
        tri=p[ix]
        normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        check(np.array_equal(raw,original) and np.array_equal(ix,indices) and
              (normal[:,1]>.001).all() and np.isfinite(p).all() and
              np.isfinite(raw[:,20:24].copy().view('<f2')).all(),'invalid new triangle')
        check(after['mesh_list'][i]['material']==m['mesh_list'][slot]['material'],'wrong shader')
    return out,after


def inside(xyz,tri):
    return all(c.area(tri[i-1],tri[i],xyz)>=-.05 for i in range(3))


def fronds(top,old):
    """Same 8-way triangle subdivision, texture phase and edge opacity as Trek13."""
    a,corner,b=old[24]
    _,e,d=old[26]
    _,_,toe=old[30]
    _,_,rim=old[32]
    _,j,nose=old[33]
    for _ in range(3):
        u,v,w=top.transpose(1,0,2)
        uv,vw,wu=(u+v)/2.,(v+w)/2.,(w+u)/2.
        top=np.concatenate([np.stack(t,1) for t in ((u,uv,wu),(uv,v,vw),(wu,vw,w),(uv,vw,wu))])
    p=top.reshape(-1,3)
    edge=np.full(len(p),np.inf)
    for v,w in ((e,a),(a,toe),(toe,b),(b,rim),(rim,nose),(nose,j),(j,corner),(corner,d),(d,e)):
        along=(w-v)[[0,2]]
        v0=p[:,[0,2]]-v[[0,2]]
        delta=v0-np.clip((v0@along)/(along@along),0.,1.)[:,None]*along
        edge=np.minimum(edge,np.linalg.norm(delta,axis=1))
    def smooth(t):
        t=np.clip(t,0.,1.)
        return t*t*(3.-2.*t)
    mask=smooth((edge-12.)/56.)*smooth((p[:,2]-2848.)/45.)
    alpha=np.rint(mask*(199+37*ts.noise(p,187))).clip(0,240).astype('u1')
    valid=alpha.reshape(-1,3).max(1)>0
    points,remap,index=np.unique(top[valid].reshape(-1,3),axis=0,return_index=True,return_inverse=True)
    opacity=alpha.reshape(-1,3)[valid].ravel()[remap]
    normal=np.broadcast_to([0.,1.,0.],points.shape)
    light=59+9*ts.noise(points,715)+6*ts.noise(points,187)
    raw=ts.rows(points+[0.,2.2,0.],normal,ts.floor_uv(points,472.,-.41),light,opacity)
    return raw,index.reshape(-1,3)


def slope(blob,g):
    import mod
    check(ts.digest(blob)==ROOM1 and ts.geometry_pin(g)==PROFILE,'unexpected slope or visual input')
    m=mod.parse(blob)
    base,p,idx=mesh(m,132)
    old=p[idx]
    _,plants,indices=mesh(m,134)
    moved=np.asarray(g['shoulder'],float)[list(REPLACE)]
    # Keep exact original corner UVs, normals and lighting on the outer joins.
    points=moved.reshape(-1,3)
    light=.61*(91+12*ts.noise(points,715)+7*ts.noise(points,187))
    normals=np.cross(moved[:,1]-moved[:,0],moved[:,2]-moved[:,0])
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    avg=np.zeros_like(points)
    for i,v in enumerate(points):
        avg[i]=normals[(moved==v).all(2).any(1)].sum(0)
    avg/=np.linalg.norm(avg,axis=1)[:,None]
    raw=ts.rows(points,avg,ts.floor_uv(points,489.,.31),light,255)
    for i,v in enumerate(points):
        j=np.flatnonzero((p==v).all(1))
        if len(j):
            raw[i]=base[j[-1]]
    removed=[i for i,q in enumerate(plants[indices].mean(1)) if any(inside(q,t)for t in old[25:27])]
    check(len(removed)==127,'unexpected original frond support')
    batches=[(132,raw,np.arange(len(raw)).reshape(-1,3)),(134,*fronds(moved,old))]
    out,after=append(blob,{132:[25,26],134:removed},batches)
    def triangles(slot):
        _,p,ix=mesh(after,slot)
        return p[ix]
    added=triangles(135)
    check(np.array_equal(added,moved),'collision and scenery split differently')
    all_faces=triangles(132)
    ramp=np.concatenate((all_faces[24:25],added[:2],all_faces[25:28],added[2:]))
    check(np.array_equal(ramp,g['shoulder']) and np.array_equal(all_faces[:24],g['retained']),
          'unmatched retained face')
    lost=sum(c.area_loss(q.tolist(),added.tolist()) for q in old[25:27])
    spill=sum(c.area_loss(q.tolist(),old[25:27].tolist()) for q in added)
    check(lost<.01 and spill<.01,'changed shoulder footprint')
    leaves=triangles(136)-[0.,2.2,0.]
    err=max(min(max(abs(c.at(t,x,z)-y)for x,y,z in tri)
                for t in added if inside(tri.mean(0),t)) for tri in leaves)
    check(err<.001,'detail separated from bank')
    def measure(faces):
        return [round(float(max(c.heights(faces,x,z))),5)for x,y,z in POSES]
    old_y,new_y=measure(old[24:30]),measure(ramp)
    before=max(abs(a-b[1])for a,b in zip(old_y,POSES))
    now=max(abs(a-b[1])for a,b in zip(new_y,POSES))
    check(before>45. and now<before,'attack profile regression')
    return out,dict(replaced=[25,26],triangles=len(ramp),preserved_deck=24,retired_detail=len(removed),
                    new_detail=len(leaves),peak_projection_error=round(float(err),6),
                    original_heights=old_y,revised_heights=new_y,original_peak=round(before,5),
                    revised_peak=round(now,5),lost_area=round(lost,6),spill_area=round(spill,6))


def native(blob,t):
    """Retain the adjoining rock/ground edge. Seat just the two free tips."""
    import mod
    check(ts.digest(blob)==ts.NATIVE_SHA,'unexpected A02n model')
    m=mod.parse(blob)
    _,p,ix=mesh(m,34)
    check(np.array_equal(ix[158:160],[[157,148,158],[158,148,146]]) and
          np.array_equal(np.flatnonzero(np.isin(ix,[146,148,157,158]).any(1)),[158,159]),
          'native fragment no longer isolated')
    native_raw,bank,bix=mesh(m,55)
    check(np.array_equal(bix[687],[638,629,639]) and
          np.array_equal(bank[[638,639]],p[[158,157]]),'unexpected adjoining turf')
    # 146 and 148 overhang two floor layers. Match the upper one, which is
    # continuous with the bank. No opaque return through the route below.
    old=p[[146,148,158,157]]+ORIGIN
    placed=old.copy()
    proof=[]
    for i in (0,1):
        x,y,z=old[i]
        check(inside(old[i],t[2696]),'changed native floor split')
        upper=c.at(t[2696],x,z)
        lower=c.heights(t,x,z)
        check(len(lower)==2 and abs(lower[1]-upper)<.001 and 68.<y-upper<71.,
              'unexpected rock height or floor multiplicity')
        placed[i,1]=upper
        proof.append(dict(x=round(float(x),5),z=round(float(z),5),original=round(float(y),5),
                          lower=round(float(lower[0]),5),upper=round(float(upper),5)))
    # The existing A02 55:687 facet supplies both UV derivatives, the colors,
    # and exact attachment vertices. No new texture or opaque border.
    raw=native_raw[[638,638,638,639]].copy()
    raw[:,:12]=ts.encode(placed-ORIGIN,'<f4')
    basis=bix[687]
    uv=native_raw[basis,20:24].copy().view('<f2').astype(float)
    matrix=np.linalg.solve(np.c_[bank[basis][:,[0,2]],np.ones(3)],uv)
    raw[:2,20:24]=ts.encode(np.c_[(placed[:2]-ORIGIN)[:,[0,2]],np.ones(2)]@matrix,'<f2')
    gx,gz,_=c.plane(t[2696])
    normal=np.array([-gx,1.,-gz])
    raw[:2,12:15]=np.rint(127.*normal/np.linalg.norm(normal)).astype('i1').view('u1')
    faces=np.array([[3,1,2],[2,1,0]])
    out,after=append(blob,{34:[158,159]},[(55,raw,faces)])
    buf,local,idx=mesh(after,68)
    actual=local+ORIGIN
    check(np.array_equal(actual[:,[0,2]],old[:,[0,2]]) and
          np.array_equal(buf[2:],native_raw[[638,639]]) and np.array_equal(idx,faces),
          'native footprint or UV seam changed')
    for i,r in enumerate(proof):
        r['revised']=round(float(actual[i,1]),5)
        check(abs(r['revised']-r['upper'])<.0001,'corner mismatch after packing')
    new=actual[idx]
    original=old[faces]
    high=[t[2696],t[3323]]
    peak=residual(high,new)[0]
    prior=residual(high,original)[0]
    check(peak<10.5 and prior>70. and (actual[:,1]<=old[:,1]).all(),'rock projection regression')
    return out,dict(original_faces=[158,159],material_source='2/55:687',corners=proof,
                    edge_bytes_unchanged=True,original_peak=float(prior),revised_peak=float(peak),
                    projected_area=round(float(sum(c.area(*f) for f in new)/2),4))


def candidate(source,collision):
    import arcpack
    import rim_collision
    from travel_floor import triangles
    check(__debug__,'run without -O')
    input_stage=Path(source).read_bytes()
    check(ts.digest(input_stage)==SCENE,'expected original Trek13 a01.arc')
    ground=Path(collision).read_bytes()
    check(ts.digest(ground)==COLLISION,'expected original Trek13 m01.arc')
    g=rim_collision.geometry(Path(collision))
    t=triangles(arcpack.read(ground)[1],'g00')
    version,rows=arcpack.read(input_stage)
    check(version==17 and len(rows)==605,'unexpected night scenery')
    reports={}
    changed=[]
    packed=input_stage
    for key,tail,patch,shape in (('coverage','m01a01n',slope,g),('rock','m01a02n',native,t)):
        i,=[i for i,(name,kind,_) in enumerate(rows) if kind==ts.MOD and name.endswith(tail)]
        name,kind,b=rows[i]
        model,report=patch(b,shape)
        rows[i]=name,kind,model
        packed=ts.container(packed,i,model)
        changed.append(name)
        reports[key]=dict(report,sha256=ts.digest(model))
    check(arcpack.read(packed)==(version,rows),'archive round-trip failure')
    return packed,dict(source=SCENE,collision=COLLISION,geometry=PROFILE,archive=ts.digest(packed),
                       records=len(rows),changed=changed,bytes_delta=len(packed)-len(input_stage),**reports)


def verify(source,collision,output):
    data,report=candidate(source,collision)
    check(Path(output).read_bytes()==data,'staged archive differs from reconstruction')
    return report


def build(source,collision,output):
    output=Path(output)
    check(output.resolve() not in (Path(source).resolve(),Path(collision).resolve()),'use a separate output')
    data,report=candidate(source,collision)
    output.parent.mkdir(exist_ok=True,parents=True)
    if not output.exists():
        with output.open('xb') as stream:
            stream.write(data)
    check(output.read_bytes()==data,'refusing to overwrite a different archive')
    return report


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ('scenery','collision','output'):
        cli.add_argument('--'+k,type=Path,required=True)
    cli.add_argument('--tools',type=Path)
    cli.add_argument('--verify-only',action='store_true')
    args=cli.parse_args()
    if args.tools:
        sys.path.insert(0,str(args.tools.resolve()))
    result=(verify if args.verify_only else build)(args.scenery,args.collision,args.output)
    print(json.dumps(result,indent=2,allow_nan=False))
