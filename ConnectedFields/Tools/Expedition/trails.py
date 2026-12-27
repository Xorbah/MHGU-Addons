"""Build footpaths, textured rock faces and collision from identical cross sections."""
from field import *
from finishing import skirt, shelter_faces, trail_colour

def shape_pond_bank(row, direction, distance):
    """Fit the left side of the Area 1 to 6 trail behind the native pond.

    The original raised shelf passed over the water even at the first
    cross section. Keep its edge fixed and slope the outer rows down into
    the existing floor. Both orientations use these same shared positions.
    """
    if distance >= 3300.:
        return
    t = np.clip((distance - 1700.) / 1600., 0., 1.)
    blend = t*t*(3.-2.*t)
    edge = row[0]
    for index, (run, drop) in enumerate(((86., 12.), (220., 75.), (335., 170.),
                                         (455., 345.), (610., 860.)), start=1):
        shore = edge + direction*run - [0., drop, 0.]
        row[index] = shore + blend * (row[index] - shore)


def strips(rooms, *, pond=None):
    if pond is None:pond=LAB.name=='pond-night'
    out=[[],[],[],[]]
    for i,j in links(rooms):
        path0,width=path(i,j)
        sections=[]
        for a,b in zip(path0,path0[1:]):
            sections.extend(np.linspace(a,b,max(1,int(np.linalg.norm(a-b)/275)),endpoint=False))
        sections.append(path0[-1])
        if (i,j) not in [(0,1),(1,2)]:
            chain=np.array(sections)
            distance=np.r_[0,np.cumsum(np.linalg.norm(np.diff(chain[:,[0,2]],axis=0),axis=1))]
            locations=np.linspace(0,distance[-1],int(distance[-1]/220)+1)
            sections=np.column_stack([np.interp(locations,distance,x) for x in chain.T])
        # Ease the rise into the lip over the last bend. Raising just the
        # final cross section makes the approach steeper than 45 degrees.
        if (i,j) in DROPS:
            lip=len(sections)-4
            weight=np.clip((locations[:lip+1]-locations[lip]+2200.)/2200.,0.,1.)
            sections[:lip+1,1]+=(DROPS[i,j]-90.)*(weight*weight*(3.-2.*weight))
            sections[lip+1:,1]-=90.*(locations[-1]-locations[lip+1:])/(locations[-1]-locations[lip])
        # Limit the cross section at tight corners so the deck never folds back.
        scales=[]
        for k,p in enumerate(sections):
            a,b=sections[max(0,k-1)],sections[min(k+1,len(sections)-1)]
            delta=np.linalg.norm(unit((b-p)[[0,2]])-unit((p-a)[[0,2]]))
            scales.append(1. if k in (0,len(sections)-1) else min(1.,.35*np.linalg.norm((b-a)[[0,2]])/max(1,width*delta)))
        last=None;dist=0
        for k,p in enumerate(sections):
            v=sections[min(k+1,len(sections)-1)]-sections[max(k-1,0)]
            n=unit(np.array([-v[2],0,v[0]]))
            if k:dist+=np.linalg.norm(p-sections[k-1])
            pinch=min(scales[max(0,k-2):k+3])
            edge=min(1.,min(k,len(sections)-1-k)*.30)
            # An outer skirt closes the view below the slope at either shoulder.
            row=[]
            for side in [-1,1]:
                r=.5+.5*np.sin(k*3.37+side*42+i*13+j*3)
                w=width*(1.06+.05*r)*pinch
                e=p+n*side*w
                # Keep collision edges fixed. Stagger the exposed stone ledges
                # above them, using long bands instead of repeating saw teeth.
                phase=dist/740+i*4+j*9+side*2.4
                rise=edge*(930+225*np.sin(phase)+130*np.cos(phase*2.1)+80*r)
                bevel=side*n*(.5+.5*np.cos(phase*1.72))
                # A low lip marks the rail. Leave a bench behind it so the
                # follow camera can look sideways without entering the cliff.
                offset=side*n
                row.append([e,e+offset*82+bevel*42+[0,edge*(30+17*r),0],
                            e+offset*(710+90*r)+bevel*88+[0,edge*(48+31*r),0],
                            e+offset*(890+65*r)+bevel*165+[0,rise*.70,0],
                            e+offset*(1240+90*r)+bevel*290+[0,rise,0],
                            e+offset*1750+[0,-1450,0]])
            row=np.array(row)
            if pond and (i,j)==(1,6):
                shape_pond_bank(row[0],-n,dist)
            if last is not None:
                def panel(mat,a,b,c,d,uv1=0,uv2=1,flip=False):
                    pts=np.array([a,b,c,d])
                    tri=np.array([[0,1,2],[2,1,3]])
                    if flip:tri=tri[:,::-1]
                    uv=np.array([[oldd/450,uv1],[dist/450,uv1],[oldd/450,uv2],[dist/450,uv2]])
                    out[mat].append((pts[tri],uv[tri]))
                # The drop ends on a lower landing. Its vertical face prevents a return climb.
                edge_row=row.copy()
                if (i,j) in DROPS and k==len(sections)-4:
                    row[:,:,1]-=DROPS[i,j]
                    panel(1,edge_row[0,0],edge_row[1,0],row[0,0],row[1,0])
                    panel(3,edge_row[0,0],edge_row[1,0],row[0,0],row[1,0])
                panel(0,last[0,0],edge_row[0,0],last[1,0],edge_row[1,0],0,width*2.15/450,True)
                for side in (0,1):
                    band=(0.,.16,1.14,2.05,2.82,5.5)
                    for l in range(len(band)-1):
                        panel(1,last[side,l],row[side,l],last[side,l+1],row[side,l+1],band[l],band[l+1],side==1)
                    if k>1 and k<len(sections)-1:
                        a=last[side,0];b=row[side,0]
                        panel(2,a-[0,120,0],b-[0,120,0],a+[0,1250,0],b+[0,1250,0])
            last=row;oldd=dist
    xyz=[np.concatenate([a for a,b in batch]) if batch else np.empty((0,3,3)) for batch in out]
    for face in xyz[0][np.cross(xyz[0][:,1]-xyz[0][:,0],xyz[0][:,2]-xyz[0][:,0])[:,1]<=0][:4]:print(face.astype(int).tolist())
    assert np.all(np.cross(xyz[0][:,1]-xyz[0][:,0],xyz[0][:,2]-xyz[0][:,0])[:,1]>0),'folded trail'
    geo=[]
    for k in (0,1):
        tri=xyz[k];uv=np.concatenate([b for a,b in out[k]])
        if k:
            from sightlines import obstructions
            tri=shelter_faces(tri,rooms)
            # The lower 7-8 switchback passes behind the upper 5-8 return wall.
            clear=~obstructions(tri,rooms,'shoulder')
            tri=tri[clear];uv=uv[clear]
        normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        mask=np.linalg.norm(normal,axis=1)>1.e-5
        tri=tri[mask];uv=uv[mask];normal=normal[mask]
        normal/=np.linalg.norm(normal,axis=1)[:,None]
        if k:
            tri=np.concatenate((tri,tri[:,::-1]));uv=np.concatenate((uv,uv[:,::-1]));normal=np.concatenate((normal,-normal))
        for a in range(0,len(tri),3600):
            v=tri[a:a+3600].reshape(-1,3)
            geom=(v,np.repeat(normal[a:a+3600],3,axis=0),uv[a:a+3600].reshape(-1,2),
                  np.arange(len(v)).reshape(-1,3),dict(slot=k+1,template=56 if k else 24))
            geo.append(geom)
    from landings import transitions
    geo.extend(transitions(xyz[0],rooms))
    # Beneath the fitted art, the source terrain forms a continuous textured bank.
    # Leave the gameplay floor undisturbed. Downward-facing catch surfaces stay hidden.
    lining=[]
    for i in rooms:
        tri=point(surface(i,'g00')[0],i)
        centers=tri.mean(1)
        radius=3500 if i==0 else 10300 if i==6 else 7900
        use=np.linalg.norm((centers-origins[i])[:,[0,2]],axis=1)<radius
        use&=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,1]>.01
        for a,b in links(rooms):
            if i not in (a,b):continue
            curve,width=path(a,b);d,h,s,length=nearest(centers,curve)
            use&=~((d<width+600)&(s>120)&(s<length-120)&(centers[:,1]>h+45))
        from sightlines import clear_cut
        from finishing import bed_lining
        underlay=bed_lining(tri[use]-[0,36,0],rooms)
        lining.extend(underlay[~clear_cut(underlay,rooms,ground=False)])
    for k in range(0,len(lining),5500):
        v=np.array(lining[k:k+5500]).reshape(-1,3)
        geo.append((v,np.tile([0.,1.,0.],(len(v),1)),np.ascontiguousarray(v[:,[0,2]]/590),np.arange(len(v)).reshape(-1,3),
                    dict(lining=True,blendMode={'type':'solid'},alphaCompare={'compLeft':'ALWAYS'},slot=1)))
    from scenery import banks,shoulders,pass_banks
    geo.extend(skirt(xyz[0],rooms))
    geo.extend(shoulders(xyz[0],rooms))
    geo.extend(banks(rooms))
    geo.extend(pass_banks(rooms))
    from outcrops import outcrops
    geo.extend(outcrops(rooms))
    return xyz[0],np.concatenate([xyz[2],xyz[2][:,::-1],xyz[3]]),geo

def join_meshes(blob,geo,rooms=ROOMS):
    """Build each section into the primary terrain. Use the stage's native soil and rock layouts."""
    m=mod.parse(blob)
    assert not m['bones'] and m['groups']==1 and m['envCount']==m['meshes']
    offsets=m['offsets'];start=offsets['meshes']
    header=bytearray(blob[:start])
    meshes=bytearray(blob[start:m['envelopes_off']])
    envelopes=bytearray(blob[m['envelopes_off']:offsets['vb']])
    vertices=bytearray(m['vb']);indices=bytearray(m['ib'])
    nb=m['vertices']
    for positions,normals,uv,faces,opts in geo:
        # MOD material indices refer to names, not the ordering of MRL records.
        mesh_id=opts.get('template',56 if opts.get('bank') else 22)
        template=m['mesh_list'][TEMPLATES[mesh_id]]
        stride=template['stride']
        assert (template['fmt'],stride) in [(0x49b4f02d,28),(0x926fd032,32)]
        count=len(positions);assert count<65535
        buf=np.zeros((count,stride),'u1')
        buf[:,:12]=np.ascontiguousarray(positions,'<f4').view('u1').reshape(-1,12)
        buf[:,12:15]=np.rint(np.clip(normals,-1,1)*127).astype('i1').view('u1')
        buf[:,15:20]=[255,73,73,73,127]
        buf[:,20:24]=np.ascontiguousarray(uv,'<f2').view('u1').reshape(-1,4)
        if stride==32:buf[:,24:28]=buf[:,20:24]
        buf[:,-4:-1]=trail_colour(positions,normals,opts,rooms)
        buf[:,-1]=opts.get('opacity',255)
        ib=np.full((len(faces),4),65535,'<u2');ib[:,:3]=faces
        part=bytearray(template['raw'])
        struct.pack_into('<H',part,2,count)
        struct.pack_into('<II',part,12,0,len(vertices))
        struct.pack_into('<III',part,24,len(indices)//2,ib.size-1,0)
        struct.pack_into('<HHH',part,38,len(meshes)//48+1,0,count-1)
        meshes+=part
        lo=positions.min(0);hi=positions.max(0);centre=(lo+hi)*.5
        env=struct.pack('<I12x4f8f16f4f',255,*centre,np.linalg.norm(hi-lo)/2,*lo,0,*hi,0,*np.eye(4).ravel(),*((hi-lo)*.5),0)
        envelopes+=env;vertices+=buf.tobytes();indices+=ib.tobytes();nb+=count
    vb=start+len(meshes)+len(envelopes);ib=vb+len(vertices)
    struct.pack_into('<H',header,8,len(meshes)//48)
    struct.pack_into('<II',header,12,nb,len(indices)//2)
    struct.pack_into('<I',header,24,len(vertices))
    struct.pack_into('<III',header,52,vb,ib,ib+len(indices))
    struct.pack_into('<I',header,128,len(meshes)//48)
    result=bytes(header+meshes+envelopes+vertices+indices+bytes(4))
    test=mod.parse(result)
    assert test['vertices']==nb and test['meshes']==len(meshes)//48 and len(test['ib'])==len(indices)
    return result
