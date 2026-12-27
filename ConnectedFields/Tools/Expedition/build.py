from field import *
from terrain import terrain,hunt
from trails import strips,join_meshes
import argparse
from sightlines import trim_native
from bank_light import shade_bank

def cut_model(b,area,rooms,*,apply_bank=True):
    m=mod.parse(b)
    a=bytearray(b)
    new_ib=bytearray()
    boxes=[]
    for i,q in enumerate(m['mesh_list']):
        vo=m['offsets']['vb']+q['streamOff']+q['vertexStart']*q['stride']
        vert=np.ndarray((q['numVertices'],3),'<f4',buffer=a,offset=vo,strides=(q['stride'],4))
        ids=np.frombuffer(a,'<u2',count=q['numIndices'],offset=m['offsets']['ib']+2*q['indexStart'])
        if not NIGHT and area!=1 and q['alpha']==0 and q['stride'] in (24,28,32):
            # Soften over-bright baked vertex lighting in direct daylight.
            rgb=np.ndarray((len(vert),3),'u1',buffer=a,offset=vo+q['stride']-4,strides=(q['stride'],1))
            rgb[:]=np.where(rgb>72,72+(rgb.astype(float)-72)*.60,rgb)
        # Broad daylight overlays are stored separately from the opaque floor.
        # Tone them together or a bright triangle survives at every cut edge.
        if not NIGHT and ((area>=2 and q['alpha'] in (0,2,3)) or (area==1 and i in (12,22,24,53,54,55))):
            if q['fmt'] in (0x207d603b,0x49b4f02d,0x926fd032):
                rgb=np.ndarray((len(vert),3),'u1',buffer=a,offset=vo+q['stride']-4,strides=(q['stride'],1))
                limit=54 if area in (1,6) else 66
                rgb[:]=np.minimum(rgb,limit+np.maximum(0.,rgb.astype(float)-limit)*.31)
        if area==0:
            vert[:]=local_rotate(vert,area)
            if q['stride']==24:
                normals=np.ndarray((len(vert),),'<u4',buffer=a,offset=vo+12,strides=(q['stride'],))
                normals[:]=(normals&0xc00ffc00)|(1023-((normals>>20)&1023))|((normals&1023)<<20)
            else:
                normals=np.ndarray((len(vert),3),'i1',buffer=a,offset=vo+12,strides=(q['stride'],1))
                normals[:]=local_rotate(normals.astype(int),0).clip(-127,127)
            off=m['envelopes_off']+144*i
            for pos in (off+16,):
                a[pos:pos+12]=np.asarray(local_rotate(np.frombuffer(a,'<f4',3,pos),area),'<f4').tobytes()
            lo=vert.min(0);hi=vert.max(0)
            struct.pack_into('<3f4x3f4x',a,off+32,*lo,*hi)
        # Fade baked high-exposure overlays at both ends, preserving
        # relative channel values and alpha. Packed normals stay untouched.
        if not NIGHT and q['fmt'] in (0x207d603b,0x49b4f02d,0x926fd032) and q['alpha'] in (0,2,3):
            from finishing import landing_weight
            weight=landing_weight(vert+origins[area],rooms)
            rgb=np.ndarray((len(vert),3),'u1',buffer=a,offset=vo+q['stride']-4,strides=(q['stride'],1))
            rgb[:]=np.rint(rgb*(1.-.45*weight[:,None])+np.clip(rgb,35,67)*.45*weight[:,None])
        if area in {edge[end] for edge,end in LANDING_PALETTE} and q['fmt'] in (0x207d603b,0x49b4f02d,0x926fd032) and q['alpha'] in (0,2,3):
            from finishing import blend_landing
            rgb=np.ndarray((len(vert),3),'u1',buffer=a,offset=vo+q['stride']-4,strides=(q['stride'],1))
            rgb[:]=blend_landing(vert+origins[area],rgb,rooms,native=True)
        if apply_bank:shade_bank(a,m,q,area,rooms)
        if q['alpha']==2 and q['fmt']==0x207d603b and q['stride']==24:
            from landings import soften_detail
            alpha=np.ndarray((len(vert),),'u1',buffer=a,offset=vo+23,strides=(24,))
            soften_detail(vert+origins[area],alpha,m['material_names'][q['material']],area,rooms)
        use=ids!=65535
        local=ids[use].astype(int)-q['vertexStart']
        assert local.min()>=0 and local.max()<len(vert),(q['vertexStart'],local.min(),local.max(),len(vert))
        # Evaluate complete triangles. Restarting a strip at an arbitrary vertex
        # reverses winding on its remaining odd triangles and leaves holes.
        assert q['prim']==4
        faces=[]
        start=0
        for end in [*np.flatnonzero(~use),len(ids)]:
            for j in range(start+2,end):
                x,y,z=ids[j-2:j+1]
                if x==y or x==z or y==z:continue
                faces.append((y,x,z) if (j-start)&1 else (x,y,z))
            start=end+1
        faces=np.array(faces,dtype='<u2').reshape(-1,3)
        tri=vert[faces.astype(int)-q['vertexStart']]
        center=tri.mean(1)
        center+=origins[area]
        d=-(center[:,2]-6500)*.90+(center[:,0]+735)*.435
        if area==1:
            keep=((d>-540)|(np.abs(center[:,0]+735)>4400)|(center[:,2]>11900)|(center[:,1]>4600))
            if 2 in rooms:
                keep&=(center[:,0]<6850)|(np.abs(center[:,2]-2660)>7000)|(center[:,1]>4500)|(center[:,0]>40000)
        elif area==0:
            keep=(d<460)&(d>-9900)&(np.abs(center[:,0]+735)<6900)&(center[:,1]<6800)
            keep|=(center[:,1]<-2200)|(np.linalg.norm(center,axis=1)>74000)
            if i in SKY:keep[:]=True
        else:
            keep=(np.linalg.norm((center-origins[area])[:,[0,2]],axis=1)<(12100 if area==6 else 9300))&(center[:,1]<origins[area,1]+7100)
            if area==2:keep&=(center[:,0]>9430)|(abs(center[:,2]-2650)>5500)
        for a0,b0 in links(rooms):
            if area not in (a0,b0):continue
            if area==0 and i in SKY:continue
            lane,width=path(a0,b0)
            delta,h,along,end=nearest(center,lane)
            keep&=~((delta<width*1.02)&(along>230)&(along<end-230)&(center[:,1]>h+45)&(center[:,1]<h+650))
            # Long slivers can cross a passage even when the triangle centre misses it.
            if area>=2:
                for probe in ((tri[:,0]+tri[:,1])*.5,(tri[:,1]+tri[:,2])*.5,(tri[:,2]+tri[:,0])*.5):
                    probe+=origins[area]
                    dp,yp,sp,tot=nearest(probe,lane)
                    keep&=~((dp<width*.96)&(sp>200)&(sp<tot-200)&(probe[:,1]>yp+28)&(probe[:,1]<yp+700))
        if area==0 and i not in SKY:
            # Very long backdrop triangles from camp can overhang the next clearing.
            keep&=(np.ptp(tri,axis=1).max(1)<11700)
        if area>=2:
            keep&=np.ptp(tri,axis=1).max(1)<10500
        keep=trim_native(tri+origins[area],keep,area,i,rooms)
        visible=faces[keep]
        if area>=2 and len(visible):
            xyz=tri[keep].reshape(-1,3)
            lo,hi=xyz.min(0),xyz.max(0)
            boxes.append((lo,hi))
            env=m['envelopes_off']+144*i
            struct.pack_into('<4f3f4x3f4x',a,env+16,*((lo+hi)*.5),np.linalg.norm(hi-lo)*.5,*lo,*hi)
            struct.pack_into('<3f',a,env+128,*((hi-lo)*.5))
        if keep.all(): words=ids.tobytes()
        elif len(visible):
            new=np.full((len(visible),4),65535,'<u2')
            new[:,:3]=visible
            words=new.tobytes()[:-2]
        else:words=struct.pack('<HHH',*([q['vertexStart']]*3))
        struct.pack_into('<II',a,m['offsets']['meshes']+48*i+24,len(new_ib)//2,len(words)//2)
        new_ib.extend(words+b'\xff\xff')
    # Local bounds drive MHGU's stage object visibility tests as the camera moves.
    if boxes:
        lo=np.min([b[0] for b in boxes],axis=0);hi=np.max([b[1] for b in boxes],axis=0)
        sphere=(*((lo+hi)*.5),float(np.linalg.norm(hi-lo)*.5))
        struct.pack_into('<4f3f4x3f4x',a,64,*sphere,*lo,*hi)
        struct.pack_into('<4f',a,m['offsets']['groups']+16,*sphere)
    struct.pack_into('<I',a,16,len(new_ib)//2)
    a=a[:m['offsets']['ib']]+new_ib
    a.extend(bytes(-len(a)%4))
    struct.pack_into('<I',a,60,len(a))
    a.extend(bytes(4))
    assert mod.parse(a)['indices']==len(new_ib)//2
    return bytes(a)

def scene(rooms,paths):
    dest=STAGE/'a01.arc'
    extra=[];models=[]
    for i in rooms:
        if i==1:continue
        raw=entries(STAGE/f'a{i:02}.arc')
        tile=next(n for n,t,b in raw if t==MOD and n.endswith(model_name(i)))
        models.append((f'Field{i:02}',tile,origins[i]))
        for n,t,b in raw:
            if t==TEX or n==tile and t in (MOD,MRL):
                extra.append((n,t,cut_model(b,i,rooms) if t==MOD else b))

    rows=[]
    for n,t,b in entries(dest):
        if t==MOD and n.endswith(model_name(1)):b=join_meshes(cut_model(b,1,rooms),paths,rooms)
        if t==sdl.T_SDL and n.endswith('-a00'):
            rows+=extra
            s=sdl.parse(b)
            for key,model,offset in models:
                slot=sdl.clone_object(s,1,key,model,(*offset,0.))
                tr=next(tr for j,k,x,tr in sdl.objects(s) if j==slot)
                for name,value in [('mCameraCheck',0),('mCameraCheckPosUse',0),('mCheckCylinderUse',0),('mVFCullLevel',0 if key=='Field00' else 2),('mDrawMode',13)]:
                    v=tr[name];sdl.set_values(s,v,[value]*len(v['times']))
            b=sdl.build(s)
        rows.append((n,t,b))
    assert all(any(n==tile and t==MOD for n,t,b in rows) for key,tile,offset in models)
    from stream import stream
    stream(rows)
    write_archive(dest,rows)
def build(rooms):
    network().require(CAMP,DROPS,links(rooms))
    if tuple(rooms)!=ROOMS:raise ValueError('Incomplete or reordered room placement')
    LAB.mkdir(parents=True,exist_ok=True)
    ground,wall,paths=strips(rooms)
    hunt()
    terrain(rooms,ground,wall)
    scene(rooms,paths)
    data={'origins':origins[rooms].tolist(),'paths':[dict(areas=[i,j],points=path(i,j)[0].tolist(),halfWidth=path(i,j)[1]) for i,j in links(rooms)]}
    (LAB/'routes.json').write_text(json.dumps(data,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--full',action='store_true',help='Build the complete expedition (default).')
    args=ap.parse_args()
    build(list(ROOMS))
