"""Author the monster greatbow bodies on the hunter's existing folding bow skeleton."""
import math
import struct

import numpy as np
import mod
import greatbow_parts as parts

# Material tiles: dark hide, bone, outer shell, growth rings, bright edge,
# forged socket, binding, and a species-specific secondary material.
COLORS = {
    **{k: v.split() for k,v in parts.PARTS.items()},
    40: '36281e ead3a3 91623e 60402c fff1ce 4e4441 884626 bc935f'.split(),
    27: ['435662','e6ddbc','dda146','c28a42','f5ead3','687e88','84979a','d3dfdd'],
}


# Free w10 slots in the pinned English installation, in equipment order.
FINALS=dict(zip((*range(60,72),92,*range(94,100),87,89),
                (2,11,24,25,27,33,36,40,43,44,45,46,*range(47,56)),strict=True))
for model,source in FINALS.items():
    COLORS[model]=list(COLORS[source]) if source!=2 else (
        '192936 d9e2dc 496279 293d4b c8faff 8e6945 633f2a 72d3dd'.split())


def paint_materials(image, family):
    """One tile per surface with continuous lengthwise grain and varied roughness."""
    height, width = image.shape[:2]
    rng = np.random.default_rng(family)
    colors=COLORS[family]
    family=FINALS.get(family,family)
    for tile, color in enumerate(colors):
        i, j = tile % 4, tile // 4
        patch = image[j*height//2:(j+1)*height//2,i*width//4:(i+1)*width//4]
        y,x = np.mgrid[:patch.shape[0],:patch.shape[1]]
        u,v=x/patch.shape[1],y/patch.shape[0]
        fiber = np.cos(2*math.pi*(u*17 + .28*np.sin(6*v+9*u)))
        pores = rng.normal(0,.027,x.shape)
        light = .97 + .07*fiber + pores
        if tile in (1,2,3,4):
            light += .09*np.cos(18*u+4*np.sin(4*v)) - .09*np.exp(-((v-.28-.03*np.sin(12*u))/.016)**2)
        if tile in (0,6,7):
            light += .10*np.cos(2*math.pi*(v*21-u*2)) * np.sin(2*math.pi*(u*13+v))
        rgb=np.array(list(bytes.fromhex(color)))
        color=parts.surface(family,tile,u,v,light,rgb) if family in parts.PARTS else light[:,:,None]*rgb
        patch[:,:,:3]=np.clip(color,0,255)
        patch[:,:,3]=255


def body(family):
    final=family in FINALS
    family=FINALS.get(family,family)
    vertices, indices = [], []

    def loft(sections, material, joint=0, sides=14, edge=None, *, spans=None):
        pts=np.array([s[:3] for s in sections],float)
        rings=[]
        for i,section in enumerate(sections):
            direction=pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]
            direction/=np.linalg.norm(direction)
            guide=[1,0,0] if abs(direction[0])<.92 else [0,1,0]
            thick=np.cross(direction,guide)
            thick/=np.linalg.norm(thick)
            wide=np.cross(thick,direction)
            if spans is not None:
                # A membrane spans from its root to a scalloped edge. Keep
                # those endpoints on the adjoining ribs even on a tight turn.
                axis=np.asarray(spans[i],float)
                axis/=np.linalg.norm(axis)
                thick=axis if np.dot(axis,thick)>0 else -axis
            rings.append((wide,thick))
        # Duplicate the UV seam and material boundaries so interpolation stays in tile.
        for i in range(len(pts)-1):
            for k in range(sides):
                tile=material(i,k) if callable(material) else material
                if edge is not None and k in (0,sides//2): tile=edge
                tri=[]
                for row,col in ((i+1,k),(i,k),(i+1,k+1),(i,k+1)):
                    a=math.tau*col/sides
                    w,h=sections[row][3:]
                    wide,thick=rings[row]
                    p=pts[row]+w*math.cos(a)*wide+h*math.sin(a)*thick
                    n=math.cos(a)*wide/w+math.sin(a)*thick/h
                    n/=np.linalg.norm(n)
                    uv=((tile%4+.045+.91*col/sides)/4,(tile//4+.045+.91*row/(len(pts)-1))/2)
                    tri.append(len(vertices))
                    vertices.append((p,n,uv,joint))
                indices.extend(tri+[65535])

        for row,adjacent in ((0,1),(len(pts)-1,len(pts)-2)):
            normal=pts[row]-pts[adjacent]
            normal/=np.linalg.norm(normal)
            for k in range(sides):
                tile=material(min(row,len(pts)-2),k) if callable(material) else material
                cap=[]
                for radius,col in ((0,k),(1,k),(1,k+1)):
                    a=math.tau*col/sides
                    c,s=radius*math.cos(a),radius*math.sin(a)
                    wide,thick=rings[row]
                    point=pts[row]+sections[row][3]*c*wide+sections[row][4]*s*thick
                    uv=((tile%4+.5+.4*c)/4,(tile//4+.5+.4*s)/2)
                    cap.append(len(vertices))
                    vertices.append((point,normal,uv,joint))
                indices.extend((cap if row else cap[::-1])+[65535])

    # The upper arm folds about joint 1. Its string seat is at y=-57 in
    # bind space. The lower seat is at -85.56 and the terrain point at -108.386.
    for upper in (False,True):
        joint=int(upper)
        start=14.8 if upper else -13.
        seat=-57.03 if upper else -85.56
        end=-68.5 if upper else -108.386
        socket=(seat-start)/(end-start)
        def station(t):
            y=start+(end-start)*t
            # Swept profiles return to the string seat and terrain contact.
            bend=math.sin(math.pi*min(t/socket,1))**1.35
            z0=6.5 if upper else 6.
            z=z0+(7.5-z0)*min(1,t/socket)+max(0,(t-socket)/(1-socket))*.5
            sweep={167:15,168:12,166:14,100:14,101:16,102:12,103:14,164:10,165:17,2:10,11:13,24:11,25:18,27:14,33:13,36:16,40:20,43:12,44:19,45:9,46:17,47:15,48:13,49:12,50:13,51:16,52:14,53:12,54:13,55:17,56:11,57:13,58:14,59:12}[family]
            if final and family==27: sweep=18
            return (-.95*min(1,t/socket)*(1-max(0,(t-socket)/(1-socket))),y,
                    z+(-1 if upper else 1)*sweep*bend)
        stations=sorted(set(np.linspace(0,1,33).tolist()+[socket]))
        if family in parts.PARTS:
            parts.limb(family,upper,station,socket,loft,final)
        elif family==2:
            # Split stone recurve with inset crystal seams and bronze ferrules.
            for side in (-1,1):
                rings=[]
                for t in stations:
                    x,y,z=station(t)
                    r=(1-t)**.72
                    rings.append((x+side*3.3*r,y,z,.12+3.6*r,.12+8*r))
                loft(rings,lambda i,k: 7 if k in (2,6) else 2,joint,8,4)
            for a in (.016,.11,.53,socket-.012):
                loft([(x,y,z,8*(1-t)**.72,10*(1-t)**.72)
                      for t in (a,a+.033) for x,y,z in [station(t)]],5,joint,10)
            for i in range(4):
                a=.075+.118*i
                loft([(x,y,z+(-1 if upper else 1)*lift,w,h)
                      for t,lift,w,h in ((a,1,4,4),(a+.07,8,5,5),(a+.14,14-i,3,4),(a+.22,19-i*2,.2,.2))
                      for x,y,z in [station(t)]],2,joint,6,7)
        elif family==40:
            # Offset along the outside of each unfolded limb. The load-bearing
            # core always runs through both nocks, ending in the ground spike.
            sign=-1 if upper else 1
            def spar(rows, tile, sides=8, edge=None):
                rings=[]
                for t,offset,width,height in rows:
                    x,y,z=station(t)
                    rings.append((x,y,z+sign*offset,width,height))
                loft(rings,tile,joint,sides,edge)
            def tine(a,b,lift,w,h,tile,edge=None,curve=0):
                spar([(a+(b-a)*u,lift*u+curve*math.sin(math.pi*u),
                       .13+w*(1-u)**.72,.12+h*(1-u)**.72)
                      for u in np.linspace(0,1,9)],tile,8,edge)
            def brace(t,r,h,tile):
                spar([(t+d,0,r*s,h*s) for d,s in
                      ((0,.9),(.006,1),(.027,1),(.033,.9))],tile,12)
            spar([(t,0,.12+(1-t)**.72*(8+1.1*math.cos(t*62)),
                   .12+(1-t)**.72*(10+1.5*math.cos(t*62))) for t in stations],
                 lambda i,k: 1 if stations[i]>.52 else (3 if i%3==0 else 7),14)
            tine(.06,.63,18,6,9,1,7,11)
            if final:
                for side in (-1,1):
                    loft([(x+side*(4+8*u),y,z+sign*(23*u+7*math.sin(math.pi*u)),
                           .12+5*(1-u),.12+7*(1-u))
                          for u in np.linspace(0,1,15) for x,y,z in [station(.07+.64*u)]],
                         lambda i,k: 3 if i<7 and i%2 else 1,joint,10)
            for a in (.11,.22,.33): brace(a,9*(1-a)+1,11*(1-a)+1,3)
            brace(.005,8.7,9.4,5)
            brace(.045,8.4,9,6)
            brace(socket-.017,2.8,3.4,5)
        elif family==27:
            def horn(t):
                x,y,z=station(t)
                if final:
                    # A single broader saber tooth, planed to a sharp distal edge.
                    return x,y,z,6.8*(1-t)**.85+.09,10.2*(1-t)**.61+.09
                return x,y,z,(1-t)**.72*5.8+.09,(1-t)**.68*8.2+.09
            def surface(i,k):
                t=stations[i]
                if final and t>.26 and k in (3,4): return 4
                return 7 if t<.10 else (1 if t<.23 else (2 if t<.88 else 4))
            loft([horn(t) for t in stations],surface,joint,16)

    # Fixed riser joins the two limb roots to the existing moving palm grip.
    if family in parts.PARTS:
        parts.riser(family,loft)
    elif family==27:
        loft([(0,-14,6,5.6,7.8),(0,-8,6,3.7,4.1),(0,7,6.3,3.7,4.1),
              (0,15,6.5,5.6,7.8)],0,sides=14)
    else:
        loft([(0,-14,6,6,5),(0,-8,6,4.7,4.2),(0,8,6.5,4.7,4.2),
              (0,16,6.5,6,5)],7,sides=12)
        for y in range(-9,11,4):
            loft([(0,y,6.2,5,4.6),(0,y+1.2,6.2,5,4.6)],6,sides=12)
    return vertices, indices


def sculpt(data, family):
    model = mod.parse(data)
    o = model['offsets']
    assert model['bones']==6 and len(model['mesh_list'])==8
    vertices, faces = body(family)
    hdr=bytearray(data[:o['vb']])
    vb,ib=bytearray(),bytearray()
    for i,mesh in enumerate(model['mesh_list']):
        first=mesh['streamOff']
        stride=mesh['stride']
        count=mesh['numVertices']
        start=mesh['indexStart']*2
        used=np.frombuffer(model['ib'],'<u2',mesh['numIndices'],start)
        stream=bytearray(model['vb'][first:first+stride*count])
        # Keep both animated string strips and the palm-bound handle. Remove
        # the donor's rigid housing and folding limbs from every draw pass.
        strips=[]
        if i in (2,6):
            for run in np.split(used,np.flatnonzero(used==65535)):
                run=run[run!=65535]
                joint_off=16 if i==2 else 20
                if any(struct.unpack_from('<2e',stream,int(v)*stride+joint_off)==(0.,2.) for v in run):
                    strips.extend([*run,65535])
            assert strips
        if i==7:
            strips.extend([*used,65535])
            for j in range(count):
                struct.pack_into('<2e',stream,j*stride+20,.08+.13*(j%8)/8,.12+.25*(j//8)/4)
            for point,normal,uv,joint in vertices:
                v=bytearray(stream[:stride])
                q=np.rint((point-model['aabb'][:3])*32767/model['invbind'][0][0]).astype(int)
                struct.pack_into('<4h',v,0,*q,0)
                struct.pack_into('<3b',v,8,*np.rint(normal*126).astype(int))
                struct.pack_into('<4e',v,16,0,joint,*uv)
                struct.pack_into('<2e',v,32,*uv)
                stream.extend(v)
            strips.extend(65535 if j==65535 else j+count for j in faces)
            count+=len(vertices)
        if i==5:
            # Native two-weight depth pass uses a short weight and byte joint IDs.
            assert stride==16 and mesh['fmt']==0xdb7da014
            for point,normal,_,joint in vertices:
                v=bytearray(stream[:stride])
                q=np.rint((point-model['aabb'][:3])*32767/model['invbind'][0][0]).astype(int)
                struct.pack_into('<4h',v,0,*q,32767)
                struct.pack_into('<3b',v,8,*np.rint(normal*126).astype(int))
                struct.pack_into('<4B',v,12,joint,0,0,0)
                stream.extend(v)
            strips.extend(65535 if j==65535 else j+count for j in faces)
            count+=len(vertices)
        if not strips:
            strips=[0,0,0,65535]
        pos=o['meshes']+48*i
        struct.pack_into('<H',hdr,pos+2,count)
        struct.pack_into('<I',hdr,pos+16,len(vb))
        struct.pack_into('<II',hdr,pos+24,len(ib)//2,len(strips)-1)
        struct.pack_into('<H',hdr,pos+42,count-1)
        vb.extend(stream)
        ib.extend(np.array(strips,dtype='<u2').tobytes())
    struct.pack_into('<II',hdr,12,model['vertices']+2*len(vertices),len(ib)//2)
    struct.pack_into('<I',hdr,24,len(vb))
    struct.pack_into('<II',hdr,56,o['vb']+len(vb),model['dataEnd']+len(vb)-len(model['vb'])+len(ib)-len(model['ib']))
    result=bytes(hdr+vb+ib+data[o['ib']+len(model['ib']):])
    check=mod.parse(result)
    assert check['local']==model['local'] and check['invbind']==model['invbind']
    for mesh in check['mesh_list']:
        used=np.frombuffer(check['ib'],'<u2',mesh['numIndices'],mesh['indexStart']*2)
        assert used[used!=65535].max()<mesh['numVertices']
    return result




