"""Follow the Trek15 Area 2 collision ridge in both night scene models.

Use the original Trek15 a01.arc and m01.arc. Only an explicitly named, new
a01.arc is produced. No launcher, process, actor or collision modifications.
Place beside chase_scene.py, chase_floor.py, trek_scenery.py and travel_floor.py.
"""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import struct
import sys
import zlib

if __name__=='__main__':
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ[name]='1'
    if os.name=='nt':
        import ctypes as ct
        ct.windll.kernel32.SetPriorityClass(ct.c_void_p(-1),0x40)  # this offline job only

import numpy as np

import chase_floor as c
from chase_scene import overlap
import trek_scenery as ts

ARC='cd54afed4c8af199032f02eb9ec125d9aa63b56316e1a8db7c53c1da5deb4b56'
MAP='34e0a20a4fa773f6b0e646baede11f8effe660d72fd855f0294b89ef36010a24'
ROOMS={1:'c9f97a3d60e02e57e8596f4751e50d25469016ab633b543e843c8b2c7858730d',
       2:'f067260dba0a506ce8f3d66c92dbea5857583aac6d1b2127e2da7f8ab062f5a9'}
O2=np.array([15000.,-80.,4350.])
# Raw independent restart-strip numbers. Earlier producers retired several
# strips, so their ordinals in a list of nondegenerate faces are different.
BASE={132:{30:'ABD'},55:{246:'DBT',247:'TBY'},50:{35:'DBT',28:'BYT'},65:{96:'BTD',95:'YTB'}}
SPLIT={'ABD':('ABP','APD'),'BDT':('DPQ','PBQ','DQT'),'BTY':('TQY','QBY')}
LEAVES={134:(132,2.2,63),125:(55,2.65,12)}


def require(value,message):
    if not value:
        raise ValueError('Area 2 ridge: '+message)


def raw_data(m,slot):
    q=m['mesh_list'][slot]
    start=q['streamOff']+q['stride']*q['vertexStart']
    raw=np.ndarray((q['numVertices'],q['stride']),'u1',buffer=m['vb'],offset=start)
    words=np.frombuffer(m['ib'],'<u2',q['numIndices'],2*q['indexStart'])
    require(q['prim']==4 and not q['indexValueOffset'] and len(words)%4==3 and
            (words[3::4]==65535).all(),'expected independent strips')
    ids=np.r_[words,np.uint16(65535)].reshape(-1,4)[:,:3].astype(int)-q['vertexStart']
    require(ids.min()>=0 and ids.max()<len(raw),'invalid vertex reference')
    return raw,raw[:,:12].copy().view('<f4').astype(float),ids


def peak(surface,reference):
    return max(abs(y-c.at(f,x,z)) for g in reference for f in surface
               for x,y,z in overlap(g,f))


def coverage(source,target):
    return sum(c.area_loss(f,target) for f in source)


def interpolate(v,w,t):
    """Interpolate encoded normal components separately. Preserve alpha and UV phase."""
    out=v.copy()
    require(0<t<1 and len(v) in (24,28),'invalid crossing')
    def mix(a,b):
        return (1.-t)*a+t*b
    if len(out)==28:
        require(np.array_equal(v[15:20],w[15:20]),'different tangent basis')
        out[12:15]=np.rint(mix(v[12:15].view('i1'),w[12:15].view('i1'))).astype('i1').view('u1')
    else:
        a,b=[int(x[12:16].copy().view('<u4')[0]) for x in (v,w)]
        require(a>>30==b>>30,'different packed flags')
        n=(a>>30)<<30
        for k in (0,10,20):
            n|=round(mix((a>>k)&1023,(b>>k)&1023))<<k
        out[12:16]=np.frombuffer(struct.pack('<I',n),'u1')
    uv=mix(v[-8:-4].copy().view('<f2').astype(float),w[-8:-4].copy().view('<f2').astype(float))
    out[-8:-4]=uv.astype('<f2').view('u1')
    out[-4:]=np.rint(mix(v[-4:],w[-4:]))
    require(abs(out[-8:-4].copy().view('<f2')-uv).max()<=.008,'UV quantization')
    return out


class Ridge:
    def __init__(self,ground,models):
        self.planes=np.asarray([ground[3016],ground[2984]]).tolist()
        b,y,a=self.planes[0]
        require(self.planes[1][1:]==[a,y] and abs(a[0]-10825.85156)<.001,'wrong ridge')
        self.start,self.end=a,y
        self.length=math.hypot(y[0]-a[0],y[2]-a[2])
        self.original={}
        anchors={}
        for slot,groups in BASE.items():
            native=slot!=132
            _,p,ix=raw_data(models[2 if native else 1],slot)
            pts=p[ix[list(groups)]]+(O2 if native else 0.)
            self.original[slot]=pts.tolist()
            for names,face in zip(groups.values(),pts):
                for name,v in zip(names,face):
                    if name in anchors:
                        require(abs(v-anchors[name]).max()<.001,'shared corner moved')
                    anchors[name]=v
        self.seams={}
        for name,edge in [('P','DB'),('Q','TB')]:
            u,v=(anchors[k] for k in edge)
            target=self.cross(u,v,0.)
            # Both room-local coordinates convert back to exactly the same
            # float32 XYZ point in world space, including the translated Y.
            for _ in range(2):
                target=(target-O2).astype('<f4').astype(float)+O2
                target=target.astype('<f4').astype(float)
            require(np.array_equal((target-O2).astype('<f4').astype(float)+O2,target)
                    and abs(self.side(target))<.001,'nonrepresentable joint')
            self.seams[name]=target

    def side(self,p):
        d=c.area(self.start,self.end,p)/self.length
        return 0. if abs(d)<.001 else d

    def height(self,p):
        return c.at(self.planes[0 if self.side(p)<=0 else 1],p[0],p[2])

    def cross(self,u,v,offset):
        f=self.side(u)
        p=u+(v-u)*(f/(f-self.side(v)))
        p[1]=self.height(p)+offset
        return p


class Panel:
    def __init__(self,m,slot,ridge):
        self.slot=slot
        self.ridge=ridge
        self.origin=O2 if slot in (50,55,65) else np.zeros(3)
        raw,p,self.ix=raw_data(m,slot)
        self.v=raw.copy()
        self.p=p+self.origin
        self.added=[]
        self.changes={}
        self.moved=[]
        self.offset=0.
        if slot in BASE:
            self.base()
        else:
            self.fronds()

    def add(self,u,v,point):
        x,z=self.p[u],self.p[v]
        t=self.ridge.side(x)/(self.ridge.side(x)-self.ridge.side(z))
        record=interpolate(self.v[u],self.v[v],t)
        record[:12]=(point-self.origin).astype('<f4').view('u1')
        self.added.append(record)
        return len(self.v)+len(self.added)-1

    def base(self):
        ids={}
        for i,names in BASE[self.slot].items():
            for k,v in zip(names,self.ix[i]):
                require(k not in ids or ids[k]==v,'shared native index changed')
                ids[k]=v
        for name,other in [('P','D'),('Q','T')]:
            if other in ids:
                ids[name]=self.add(ids[other],ids['B'],self.ridge.seams[name])
        for i,name in BASE[self.slot].items():
            self.changes[i]=[[ids[k] for k in corners] for corners in SPLIT[''.join(sorted(name))]]

    def fronds(self):
        support,self.offset,expected=LEAVES[self.slot]
        tri=self.p[self.ix]
        mask=np.zeros(len(tri),bool)
        for f in self.ridge.original[support]:
            pts=np.asarray(f)
            candidates=np.flatnonzero((tri.max(1)>pts.min(0)-[.1,5,.1]).all(1)&
                                      (tri.min(1)<pts.max(0)+[.1,5,.1]).all(1))
            for i in candidates:
                xyz=tri[i]
                if c.area(*xyz)<=.001:
                    continue
                if (all(c.area(f[k-1],f[k],xyz.mean(0))>=-.1 for k in range(3)) and
                    all(abs(y-c.at(f,x,z)-self.offset)<.001 for x,y,z in xyz)):
                    mask[i]=True
        require(mask.sum()==expected,'unexpected original projected coverage')
        shared=set(np.unique(self.ix[~mask]))
        for i in np.unique(self.ix[mask]):
            p=self.p[i]
            y=self.ridge.height(p)+self.offset
            if abs(y-p[1])<.001:
                continue  # keep exact original perimeter and incident triangles
            require(i not in shared and -.001<y-p[1]<10.,'unrelated or shared projection')
            self.v[i,4:8]=np.array([y],'<f4').view('u1')
            self.moved.append(int(i))
        joins={}
        for i in np.flatnonzero(mask):
            ids=self.ix[i]
            self.changes[int(i)]=[]
            for sign in (-1,1):
                polygon=[]
                for u,v in zip(np.roll(ids,1),ids):
                    a,b=self.p[u],self.p[v]
                    sa,sb=self.ridge.side(a),self.ridge.side(b)
                    if sa*sb<0:
                        key=tuple(sorted((u,v)))
                        if key not in joins:
                            joins[key]=self.add(u,v,self.ridge.cross(a,b,self.offset))
                        polygon.append(joins[key])
                    if sign*sb>=0:
                        polygon.append(int(v))
                for j in range(2,len(polygon)):
                    self.changes[int(i)].append([polygon[0],polygon[j-1],polygon[j]])

    def data(self):
        vertices=np.vstack((self.v,self.added))
        # Supersede only selected restart strips. Retain all other words and
        # the relative draw order within the original mesh, including alpha.
        ix=[]
        current=0
        selected=[]
        for i in sorted(self.changes):
            ix.extend(self.ix[current:i])
            current=i+1
            selected.extend(range(len(ix),len(ix)+len(self.changes[i])))
            ix.extend(self.changes[i])
        ix.extend(self.ix[current:])
        self.selected=selected
        return vertices,np.asarray(ix,int)


def ranges(q):
    pos=q['streamOff']+q['stride']*q['vertexStart']
    return (pos,pos+q['numVertices']*q['stride']),(q['indexStart']*2,(q['indexStart']+q['numIndices'])*2)


def patch(blob,m,slots,ridge):
    """Enlarge only the original draw streams; preserve their order and shader state."""
    import mod
    off=m['offsets']
    header=bytearray(blob[:off['vb']])
    panels={}
    edits=[[],[]]
    for slot in slots:
        panel=panels[slot]=Panel(m,slot,ridge)
        v,ix=panel.data()
        q=m['mesh_list'][slot]
        i=q['vertexStart']
        require(q['minV']==i and q['maxV']==i+q['numVertices']-1 and
                i+len(v)<65535 and ix.min()>=0 and ix.max()<len(v),'invalid index limits')
        words=np.full((len(ix),4),65535,'<u2')
        words[:,:3]=ix+i
        pos=off['meshes']+48*slot
        struct.pack_into('<H',header,pos+2,len(v))
        struct.pack_into('<I',header,pos+28,words.size-1)
        struct.pack_into('<H',header,pos+42,i+len(v)-1)
        vr,ir=ranges(q)
        edits[0].append((*vr,v.tobytes()))
        edits[1].append((*ir,words.ravel()[:-1].tobytes()))
    def shift(which,point):
        return sum(len(buf)-(b-a) for a,b,buf in edits[which] if b<=point)
    def apply(which,source):
        edited=bytearray()
        prior=0
        for a,b,buf in sorted(edits[which]):
            require(prior<=a<b<=len(source),'overlapping edits')
            edited+=source[prior:a]
            edited+=buf
            prior=b
        edited+=source[prior:]
        return edited
    for slot,q in enumerate(m['mesh_list']):
        (v,_),(i,_)=ranges(q)
        pos=off['meshes']+slot*48
        struct.pack_into('<I',header,pos+16,q['streamOff']+shift(0,v))
        struct.pack_into('<I',header,pos+24,q['indexStart']+shift(1,i)//2)
    vb,ib=apply(0,m['vb']),apply(1,m['ib'])
    count=m['vertices']+sum(len(panel.added) for panel in panels.values())
    struct.pack_into('<II',header,12,count,len(ib)//2)
    struct.pack_into('<I',header,24,len(vb))
    struct.pack_into('<II',header,56,len(header)+len(vb),len(header)+len(vb)+len(ib))
    out=bytes(header+vb+ib+blob[m['dataEnd']:])
    after=mod.parse(out)
    require(all(after[k]==m[k] for k in ('aabb','sphere','group_list','material_names','meshes','envCount'))
            and out[m['envelopes_off']:off['vb']]==blob[m['envelopes_off']:off['vb']]
            and out[after['dataEnd']:]==blob[m['dataEnd']:] and after['vertices']==count,
            'room metadata changed')
    for i,(a,b) in enumerate(zip(m['mesh_list'],after['mesh_list'])):
        volatile={'streamOff','indexStart','raw'}
        if i in slots:
            volatile.update(('numVertices','numIndices','maxV'))
        require(all(a[k]==b[k] for k in a if k not in volatile),'shader, bounds or draw order changed')
        if i in slots:
            continue
        for key,(u,v),(x,y) in zip(('vb','ib'),ranges(a),ranges(b)):
            require(memoryview(m[key])[u:v]==memoryview(after[key])[x:y],'unrelated stream changed')
    reports={}
    geometry={}
    for slot,panel in panels.items():
        data,points,ix=raw_data(after,slot)
        original,old_points,_=raw_data(m,slot)
        expected,expected_ix=panel.data()
        require(np.array_equal(data,expected) and np.array_equal(ix,expected_ix),'bad readback')
        base=data[:len(original)].copy()
        if panel.moved:
            base[panel.moved,4:8]=original[panel.moved,4:8]
        require(np.array_equal(base,original),'original attributes changed')
        require((points>=old_points.min(0)).all() and (points<=old_points.max(0)).all(),
                'new point outside original mesh bounds')
        require(np.array_equal(np.delete(ix,panel.selected,axis=0),
                               np.delete(panel.ix,sorted(panel.changes),axis=0)),'other strip changed')
        old=panel.p[panel.ix[list(panel.changes)]]
        new=(points+panel.origin)[ix[panel.selected]]
        geometry[slot]=new
        require(all(c.area(*f)>.01 for f in new),'bad winding or degenerate split')
        dy=[0.,panel.offset,0.]
        prior=peak((old-dy).tolist(),ridge.planes)
        revised=peak((new-dy).tolist(),ridge.planes)
        require(revised<.0001 and prior>5.,'bad ridge or projection readback')
        reports[str(slot)]=dict(raw_faces=len(old),new_faces=len(new),added_vertices=len(panel.added),
                                lifted_vertices=len(panel.moved),projection=panel.offset,
                                before=round(float(prior),8),after=round(float(revised),8))
    return out,geometry,reports


def verify_surface(geometry,ridge):
    # These materials order the same source faces differently within their strips.
    def canonical(faces):
        return sorted(tuple(tuple(v) for v in tri) for tri in faces)
    require(canonical(geometry[55])==canonical(geometry[50])==canonical(geometry[65]),
            'duplicated material layers disagree')
    for name,p in ridge.seams.items():
        for slot in ((132,55,50,65) if name=='P' else (55,50,65)):
            require((geometry[slot]==p).all(2).any(),'cut point not shared')
    # Compare the combined opaque footprint after the renderer translates A02
    # back to float32 world space. Original D differs by half an ULP locally.
    def world(f):
        return np.asarray(f,'<f4').astype(float).tolist()
    old=world(ridge.original[132]+ridge.original[55])
    new=world(geometry[132].tolist()+geometry[55].tolist())
    lost,spill=coverage(old,new),coverage(new,old)
    require(lost<.0001 and spill<.0001,'opaque footprint changed')
    def boundary(tris):
        from collections import Counter
        counts=Counter(tuple(sorted((tuple(t[k-1]),tuple(t[k])))) for t in tris for k in range(3))
        require(max(counts.values())==2,'overlapping edges')
        return {edge for edge,count in counts.items() if count==1}
    require(boundary(old)==boundary(new),'different outer perimeter or open internal edge')
    def sample(tris,x,z):
        h=c.heights(tris,x,z)
        return max(h) if h else None
    poses=[]
    for x,y,z in c.OBSERVED:
        target=sample(ridge.planes,x,z)
        if target is None:
            continue  # first recorded pose is on the unchanged shoulder
        poses.append(dict(x=x,z=z,collision=target,before=sample(old,x,z),after=sample(new,x,z)))
    require(len(poses)==1 and abs(poses[0]['after']-poses[0]['collision'])<.0001,
            'recorded chase pose mismatch')
    # .481 is the original, pre-existing native grade on 2984.
    grade=max(math.hypot(*c.plane(f)[:2]) for f in new)
    require(grade<=max(math.hypot(*c.plane(f)[:2])for f in ridge.planes)+.00001,
            'new slope exceeds native slope')
    return dict(shared={k:v.tolist() for k,v in ridge.seams.items()},native_copies_equal=True,
                perimeter_unchanged=True,lost_area=lost,extra_area=spill,peak_grade=round(grade,7),
                original_opaque=round(float(peak(old,ridge.planes)),8),
                revised_opaque=round(float(peak(new,ridge.planes)),8),chase=poses[0])


def directory(raw):
    magic,version,count=struct.unpack_from('<4sHH',raw)
    require((magic,version,count)==(b'ARC\0',17,605),'expected Trek15 night archive')
    data=memoryview(raw)
    result=[]
    end=struct.unpack_from('<I',raw,88)[0]
    for i in range(count):
        name,kind,size,flags,offset=struct.unpack_from('<64s4I',raw,12+80*i)
        require(offset==end and flags>>29==2,'unknown compression or stream order')
        end+=size
        result.append((name.split(b'\0')[0].decode('ascii'),kind,flags,data[offset:end]))
    require(end==len(raw),'unexpected archive suffix')
    return result


def candidate(source,collision):
    import arcpack,mod
    from travel_floor import triangles
    require(__debug__,'run without -O')
    terrain=Path(collision).read_bytes()
    require(ts.digest(terrain)==MAP,'expected original Trek15 m01.arc')
    floor=triangles(arcpack.read(terrain)[1],'g00')
    active=np.cross(floor[:,1]-floor[:,0],floor[:,2]-floor[:,0])[:,1]>.0001
    del terrain
    raw=Path(source).read_bytes()
    require(ts.digest(raw)==ARC,'expected original Trek15 a01.arc')
    items=directory(raw)
    models={}
    blobs={}
    at={}
    for room in (1,2):
        i,=[i for i,(name,kind,_,_) in enumerate(items) if kind==ts.MOD and name.endswith(f'm01a0{room}n')]
        b=zlib.decompress(items[i][3])
        require(ts.digest(b)==ROOMS[room],'unexpected original room')
        models[room]=mod.parse(b)
        blobs[room]=b
        at[room]=i
    ridge=Ridge(floor[active],models)
    del floor
    geometry={}
    details={}
    replacements={}
    for room,slots in ((1,[125,132,134]),(2,[50,55,65])):
        out,meshes,info=patch(blobs.pop(room),models.pop(room),slots,ridge)
        geometry.update(meshes)
        details[room]=dict(sha256=ts.digest(out),meshes=info)
        replacements[at[room]]=out
    coverage_report=verify_surface(geometry,ridge)
    packed=bytearray(raw[:struct.unpack_from('<I',raw,88)[0]])
    for i,(name,kind,flags,stream) in enumerate(items):
        if i in replacements:
            b=replacements[i]
            stream=zlib.compress(b,1)
            flags=(flags&0xe0000000)|len(b)
        struct.pack_into('<3I',packed,12+i*80+68,len(stream),flags,len(packed))
        packed+=stream
    # Read back each changed stream and compare the other compressed streams directly.
    for i,(old,new) in enumerate(zip(items,directory(packed))):
        require(old[:2]==new[:2],'unexpected entry change')
        if i in replacements:
            require(new[2]&0x1fffffff==len(replacements[i]) and zlib.decompress(new[3])==replacements[i],
                    'changed model failed round-trip')
        else:
            require(old[2:]==new[2:],'unrelated compressed data changed')
    return packed,dict(source=ARC,collision=MAP,archive=ts.digest(packed),records=len(items),
                       changed=[items[i][0]for i in replacements],bytes_delta=len(packed)-len(raw),
                       unchanged_compressed=len(items)-len(replacements),rooms=details,coverage=coverage_report)


def verify(source,collision,output):
    data,report=candidate(source,collision)
    require(Path(output).read_bytes()==data,'staged scenery differs')
    return report


def build(source,collision,output):
    output=Path(output)
    require(output.resolve() not in (Path(source).resolve(),Path(collision).resolve()),'use a separate output')
    data,report=candidate(source,collision)
    output.parent.mkdir(exist_ok=True,parents=True)
    if not output.exists():
        with output.open('xb') as stream:
            stream.write(data)
    require(output.read_bytes()==data,'refusing to overwrite a different archive')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('scenery','collision','output'):
        parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--tools',type=Path)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    if args.tools:sys.path.insert(0,str(args.tools.resolve()))
    report=(verify if args.verify_only else build)(args.scenery,args.collision,args.output)
    print(json.dumps(report,indent=2,allow_nan=False))
