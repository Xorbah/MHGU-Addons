"""Close exposed sight lines around the cropped native rooms using their surrounding banks."""
from field import *

def shoulders(deck,rooms):
    """Low stone clusters just outside the walkable ribbon, using native materials."""
    rng=np.random.default_rng(14022)
    panels=deck.reshape(-1,2,3,3)
    starts=panels[:,0,[2,0]]
    ends=panels[:,1,[1,0]]
    centers=starts.mean(1)
    breaks=np.r_[0,1+np.flatnonzero(np.linalg.norm(ends[:-1].mean(1)-centers[1:],axis=1)>1),len(panels)]
    pieces={60:[],62:[]}
    for first,last in zip(breaks,breaks[1:]):
        for side in (0,1):
            for k in range(first+3,last-3):
                if rng.random()>.20:continue
                outward=unit(starts[k,side]-centers[k])
                along=np.array([-outward[2],0,outward[0]])
                size=rng.uniform(85.,230.)
                kind=60 if rng.random()<.54 else 62
                for scale,offset in [(1.,0.),(.53,.95),(.32,-.91)]:
                    r=size*scale
                    origin=starts[k,side]+outward*(r*.95+58.+scale*235.)+along*offset*size
                    angle=np.arange(6)*np.pi/3+rng.uniform(-.25,.25,6)
                    radial=np.cos(angle)[:,None]*along*1.14+np.sin(angle)[:,None]*outward*.85
                    h=min(133.,r*rng.uniform(.72,1.15))
                    rings=[]
                    for elevation,width in [(-.65,.98),(.34,1.),(.82,.68),(1.,.38)]:
                        points=origin+r*radial*width*rng.uniform(.77,1.16,(6,1))
                        points[:,1]+=h*(elevation+rng.uniform(-.09,.09,6))
                        rings.append(points)
                    tri=pieces[kind]
                    for a,b in zip(rings,rings[1:]):
                        for u in range(6):
                            v=(u+1)%6
                            tri.extend([[a[u],a[v],b[u]],[b[u],a[v],b[v]]])
                    top=rings[-1]
                    tri.extend([[top[0],top[j],top[j+1]] for j in range(1,5)])
    for template,tri in pieces.items():
        if not tri:continue
        from finishing import shelter_rocks
        points=shelter_rocks(np.array(tri),rooms)
        if not len(points):continue
        normal=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
        normal/=np.maximum(np.linalg.norm(normal,axis=1)[:,None],1.e-7)
        horizontal=abs(normal[:,1])>.65
        u=np.where(((abs(normal[:,0])>abs(normal[:,2]))&~horizontal)[:,None],points[:,:,2],points[:,:,0])
        v=np.where(horizontal[:,None],points[:,:,2],-points[:,:,1])
        uv=np.stack([u,v],axis=2)/645.
        # The engine culls back faces. Reverse the outward side of mirrored clusters.
        for i in range(0,len(points),40):
            p=points[i:i+40]
            n=normal[i:i+40]
            flip=np.sum((p.mean(1)-p.mean((0,1)))*n,axis=1)<0
            p[flip]=p[flip,::-1]
            uv[i:i+40][flip]=uv[i:i+40][flip,::-1]
            n[flip]*=-1
        for k in range(0,len(points),3600):
            v=points[k:k+3600].reshape(-1,3)
            yield (v,np.repeat(normal[k:k+3600],3,axis=0),uv[k:k+3600].reshape(-1,2),
                   np.arange(len(v)).reshape(-1,3),dict(slot=2,template=template,stone=True))

def pass_banks(rooms):
    """Ground the exposed cliff lips along the passes into Area 2."""
    from sightlines import obstructions
    faces,coords=[],[]
    for edge,begin,finish,peak in [((2,6),220.,6600.,1920.),((1,2),730.,6000.,1320.)]:
        if edge not in links(rooms):continue
        lane,width=path(*edge)
        d=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(lane[:,[0,2]],axis=0),axis=1))]
        ticks=np.linspace(begin,finish,1+int((finish-begin)/210.))
        points=np.stack([np.interp(ticks,d,axis) for axis in lane.T],axis=1)
        for side in [-1.,1.]:
            row=None
            for k,mid in enumerate(points):
                axis=points[min(k+1,len(ticks)-1)]-points[max(k-1,0)]
                outward=side*unit(np.array([-axis[2],0.,axis[0]]))
                s=ticks[k]
                phase=s/720.+side*2.
                weight=min(1.,(s-begin)/1260.,(finish-s)/1450.)
                lift=weight*(peak+200*np.sin(phase)+101*np.cos(phase*2.17)+67*np.sin(phase*4.73))
                shelf=width+493+64*np.cos(phase*2.4)
                band=[]
                for level,(offset,height) in enumerate([(0,-1400),(0,-115),(76,.68),(280,1.),(950,.8),(1510,-1650)]):
                    radius=shelf+offset+47*np.sin(phase*3.54+level)
                    up=height if height<0 else height*lift-95
                    position=mid+radius*outward+[0.,up,0.]
                    uv=np.array([s, -position[1]+offset*.28])/840.
                    band.append((position,uv))
                if row is not None:
                    for a,b,c,e in zip(row,row[1:],band,band[1:]):
                        for face in [(a,c,b),(c,e,b)]:
                            faces.append([v[0] for v in face])
                            coords.append([v[1] for v in face])
                row=band
    if not faces:return
    tri,uv=np.array(faces),np.array(coords)
    blocked=obstructions(tri,rooms,'camera') | obstructions(tri,rooms,'landing')
    tri,uv=tri[~blocked],uv[~blocked]
    tri=np.concatenate([tri,tri[:,::-1]])
    uv=np.concatenate([uv,uv[:,::-1]])
    normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normal/=np.maximum(np.linalg.norm(normal,axis=1)[:,None],1.e-8)
    v=tri.reshape(-1,3)
    yield v,np.repeat(normal,3,axis=0),uv.reshape(-1,2),np.arange(len(v)).reshape(-1,3),dict(slot=2,bank=True)

def banks(rooms):
    # Keep the paths open through the enclosing banks. Each part is free of
    # collision and sits behind the playable rim or underneath an existing slope.
    centres=[];radii=[]
    for i in rooms:
        centres.append(origins[i].copy() if i!=0 else np.array([-2850.,430,8900]))
        radii.append([3650,8300,7680,8020,7570,8000,11400,8080,7600,9100,8450,7900][i])
    polys=[]
    lanes=[path(*edge) for edge in links(rooms)]
    for i,(cx,cy,cz) in enumerate(centres):
        k=np.arange(100)
        angle=k*2*np.pi/len(k)
        radial=np.stack([np.cos(angle),np.zeros(len(k)),np.sin(angle)],axis=1)
        r=radii[i]+420*np.sin(angle*5+i)+190*np.cos(angle*11)
        if i==0:r*=.94
        rise=(3450 if i!=0 else 2180)+490*np.cos(3*angle+i)+280*np.sin(8*angle)+141*np.cos(21*angle)
        base=centres[i]+radial*r[:,None]
        clear=np.ones(len(k),bool)
        for lane,width in lanes:
            d,y,_,_=nearest(base,lane)
            clear&=(d>width+1750)
        for j,centre in enumerate(centres):
            if i==j:continue
            clear&=np.linalg.norm((base-centre)[:,[0,2]],axis=1)>radii[j]*.76
        rim=[]
        for n,(inset,t) in enumerate([(360,-1.65),(-175,.02),(0,.62),(380,.96),(1020,1.08),(1780,-1.34)]):
            q=base+radial*(inset+160*np.sin(angle*15+i+n))[:,None]
            q[:,1]+=t*rise
            rim.append(q)
        for a,b in zip(rim,rim[1:]):
            for u in range(len(k)):
                v=(u+1)%len(k)
                if not (clear[u] and clear[v]): continue
                polys.extend(([a[u],b[u],a[v]],[a[v],b[u],b[v]]))
        # Cap the bank at both sides of every gate. Otherwise its ends are
        # hollow sheets when the hunter approaches from the next area.
        for u in range(len(k)):
            if not clear[u] or clear[u-1]==clear[(u+1)%len(k)]:continue
            edge=np.array([r[u] for r in rim])
            pivot=edge.mean(0)
            for j in range(len(edge)):
                polys.append([pivot,edge[j-1],edge[j]])
    from sightlines import obstructions
    tri=np.array(polys)
    tri=tri[~obstructions(tri,rooms,'shoulder')]
    normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    # Project each cliff face on the plane with the greatest visible area.
    uv=np.stack([np.where((abs(normal[:,0])>abs(normal[:,2]))[:,None],tri[:,:,2],tri[:,:,0]),-tri[:,:,1]],axis=2)/930
    tri=np.concatenate([tri,tri[:,::-1]]);uv=np.concatenate([uv,uv[:,::-1]]);normal=np.concatenate([normal,-normal])
    for k in range(0,len(tri),3900):
        v=tri[k:k+3900].reshape(-1,3)
        yield v,np.repeat(normal[k:k+3900],3,axis=0),uv[k:k+3900].reshape(-1,2),np.arange(len(v)).reshape(-1,3),dict(slot=2,bank=True)
