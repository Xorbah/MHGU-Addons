from field import *
from habitat import camp,gathering,quests,IPS,departure

def select(i,mid,rooms):
    # Area 1's northern path shares a closely fitted seam with camp.
    d=-(mid[:,2]-6500)*.90+(mid[:,0]+735)*.435
    if i==0:return d<190
    if i==1:return ((d>-190)|(abs(mid[:,0]+735)>4300))&(mid[:,0]<6750 if 2 in rooms else True)
    if i==2:return (mid[:,0]>9350)|(abs(mid[:,2]-2600)>4000)
    return np.ones(len(mid),bool)

def landing_faces(tri,p):
    # A large native triangle can extend under the trail endpoint even if
    # its centre falls in the cut. Keep its actual supporting surface.
    a,b,c=tri.transpose(1,0,2)
    u,v,d=b-a,c-a,p-a
    det=u[:,0]*v[:,2]-u[:,2]*v[:,0]
    div=np.where(det<-.001,det,1.)
    x=(d[:,0]*v[:,2]-d[:,2]*v[:,0])/div
    z=(d[:,2]*u[:,0]-d[:,0]*u[:,2])/div
    offset=x*u[:,1]+z*v[:,1]-d[:,1]
    return (det<-.001)&(x>=-1.e-5)&(z>=-1.e-5)&(x+z<=1.00001)&(abs(offset)<40.)

def trim_overlaps(deck,faces,labels,attrs,rooms):
    # Some background floors extend thousands of units past the original
    # exits. A centroid-only cut misses their corners. Subdivide only the
    # offending portions, leaving the rest of the floor and its material.
    from clearance import high_faces
    tri=np.asarray(faces)
    crossings=high_faces(deck,tri)
    tags=np.asarray(labels)
    records=np.asarray(attrs)
    parent=np.arange(len(tri))
    for edge,hits in zip(links(rooms),crossings):
        if not hits:continue
        route,width=path(*edge)
        active=np.isin(parent,hits)
        work=tri[active]
        ids=np.flatnonzero(active)
        saved=[tri[~active]]
        sources=[np.flatnonzero(~active)]
        levels=[]
        while len(work):
            middle=work.mean(1)
            radius=np.linalg.norm(work-middle[:,None,:],axis=2).max(1)
            d,h,s,length=nearest(middle,route)
            dy=middle[:,1]-h
            margin=np.minimum.reduce([.86*width-d,s-320.,length-320.-s,dy-35.,570.-dy])
            keep=(margin < -radius*1.4)|((radius<48)&(margin<0))
            split=(radius>=48)&(abs(margin)<=radius*1.4)
            levels.append((work,ids,keep,split))
            a,b,c=work[split].transpose(1,0,2)
            ab,bc,ca=(a+b)/2,(b+c)/2,(c+a)/2
            work=np.concatenate([np.stack(part,axis=1) for part in
                                 [(a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca)]])
            ids=np.tile(ids[split],4)
        # Collapse subdivisions wholly outside the cut back to their original
        # faces. Only the cells straddling a cut need extra triangles.
        whole=np.zeros(0,bool)
        for work,ids,keep,split in reversed(levels):
            keep[split]=whole.reshape(4,-1).all(axis=0)
            whole=keep
        emit=np.ones(len(levels[0][0]),bool)
        for work,ids,keep,split in levels:
            saved.append(work[emit & keep])
            sources.append(ids[emit & keep])
            emit=np.tile((emit & ~keep)[split],4)
        # Children inherit the original floor group and collision flags.
        tri=np.concatenate(saved)
        parent=parent[np.concatenate(sources)]
    return list(tri),list(tags[parent]),list(records[parent])

def stitch(rooms,ext,extra):
    group_ranges={}
    faces=[];groups=b'';labels=[];attrs=[]
    for area in rooms:
        tri,tags,gr,attr=surface(area,ext)
        group_ranges[area]=(len(groups)//32,(len(groups)+len(gr))//32)
        tri=point(tri,area)
        mid=tri.mean(1)
        keep=select(area,mid,rooms)
        if ext=='g00':
            keep&=(np.ptp(tri,axis=1).max(1)<5900)
            supports=np.zeros(len(tri),bool)
        for i,j in links(rooms):
            if area not in (i,j):continue
            route,width=path(i,j)
            closest=mid[:,[0,2]]
            if ext=='w00':
                # Distance to a wall segment, including the tall invisible end gates.
                near=np.zeros(len(tri),bool)
                for a,b in zip(route,route[1:]):
                    for q in np.linspace(a,b,1+int(np.ceil(np.linalg.norm(a-b)/220))):
                        for k in [0,1,2]:
                            u=tri[:,k];v=tri[:,(k+1)%3]-u
                            dx=q[0]-u[:,0];dz=q[2]-u[:,2]
                            t=np.clip((dx*v[:,0]+dz*v[:,2])/np.maximum(.001,v[:,0]**2+v[:,2]**2),0,1)
                            near|=(dx-t*v[:,0])**2+(dz-t*v[:,2])**2 < (width*.97)**2
                keep&=~near
            else:
                d,h,s,length=nearest(mid,route)
                supports|=landing_faces(tri,route[0 if area==i else -1])
                keep&=~((d<width*.94)&(s>270)&(s<length-270)&(mid[:,1]>h-30))
        if ext=='g00':keep|=supports
        if area==1:
            index=np.argmin(np.linalg.norm(mid-[3600,-300,2600],axis=1))
            trail_tag=int(tags[index])+len(groups)//32
            trail_attr=attr[index]
        if ext=='g00' and area==6 and 4 in rooms:
            # A removed native triangle straddles the final 4–6 cross section.
            # Keep only the tip on the clearing side. Select by the missing
            # support from the walk, not by an archive-specific face number.
            from layers import side, triangles
            probe=np.array([19760.45,34.74,-11459.72])
            found=np.flatnonzero(landing_faces(tri,probe)&~keep)
            assert len(found)==1, 'Area 6 landing support changed'
            idx=int(found[0])
            route,_=path(4,6)
            forward=(route[-1]-route[-2])[[0,2]]
            fragment=side(tri[idx],lambda v:np.dot((v-route[-1])[[0,2]],forward))
            pieces=list(triangles(fragment))
            assert pieces and landing_faces(np.array(pieces),probe).any()
            for face in pieces:
                faces.append(face)
                labels.append(int(tags[idx])+len(groups)//32)
                attrs.append(attr[idx])
        faces.extend(tri[keep]);labels.extend(tags[keep].astype(int)+len(groups)//32)
        attrs.extend(attr[keep]);groups+=gr
    if ext=='g00':faces,labels,attrs=trim_overlaps(extra,faces,labels,attrs,rooms)
    if ext=='g00' and 2 in rooms and 6 in rooms:
        from layers import resolve, EDGE
        faces,labels,attrs=resolve(faces,labels,attrs,extra,group_ranges,path(*EDGE)[0])
    faces.extend(extra);labels.extend([trail_tag]*len(extra));attrs.extend([trail_attr]*len(extra))
    tri=np.array(faces)
    v,ix=np.unique(tri.reshape(-1,3).astype('<f4'),axis=0,return_inverse=True)
    ix=ix.reshape(-1,3)
    normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-9)
    count=len(ix)
    assert count<65535 and len(v)<65535
    tris=b''.join(struct.pack('<3f3HH',*norm,*face,k)+r.tobytes()[20:] for norm,face,k,r in zip(normals,ix,labels,attrs))
    polys=b''.join(struct.pack('<HH4sH',i,65535,b'\xff'*4,k) for i,k in enumerate(labels))
    lo=v.min(0)-2;hi=v.max(0)+2
    box=struct.pack('<3f4x3f4x',*lo,*hi)
    node=bytes([16])*4+bytes(12)+b''.join(struct.pack('<4f',*([k]*4)) for k in (*lo,*hi))
    raw=b'BVHC'+struct.pack('<III',0x77b17b24,1,0)+box+struct.pack('<I12x',1)+node
    g=dict(nA=count,nB=count,nC=len(v),nG=len(groups)//32,bbox=box,parts=[dict(bbox=box,id=0,pairs=(0,count,0,count,0,len(v)))],
           tris=tris,polys=polys,verts=np.pad(v,((0,0),(0,1))).astype('<f4').tobytes(),groups=groups,bvh=dict(nodes=1,raw=raw))
    g['aabb']=sbc.build_aabbs(g);g['grids']=[sbc.build_grid(g,0,*sbc.grid_dims(box,750))]
    return sbc.write_gu(g)

def terrain(rooms,ground,wall):
    merged={ext:stitch(rooms,ext,m) for ext,m in [('g00',ground),('w00',wall)]}
    for ext,blob in merged.items():
        obj=sbc.parse(blob);assert sbc.write_gu(obj)==blob
        print(ext,obj['nA'],obj['nC'],flush=True)
    rows=[]
    for n,t,b in mapfiles():
        if t==IPS and n.endswith('m01d'):b=gathering(b)
        if t==0x65375d5 and 'm01a00d' in n:b=departure(sis.parse(b))
        if 'm01a01d' in n:
            if t==0x065375d5:
                b=camp(sis.parse(b))
            if t==sbc.T_SBC:
                for ext in merged:
                    if n.endswith((ext,ext+'-shell')):b=merged[ext]
        rows.append((n,t,b))
    write_archive(MAP,rows)
def hunt():
    quests()
