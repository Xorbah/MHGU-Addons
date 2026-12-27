"""Add the nock sockets and palm grip to the private GU bow mesh."""
import math
import struct
import mod

NOCK = (-.65, -1.9, -23.2)
PALM = (-17., -18., -30.)

def contact_model(data):
    m = mod.parse(data)
    o = m['offsets']
    assert m['bones'] == 3 and m['meshes'] == 7
    mats = list(m['local'])
    inv = list(m['invbind'])
    bones = bytearray(data[o['bones']:o['bones'] + 72])
    for index, parent, point in ((3, 2, NOCK), (4, 0, PALM), (5, 2, NOCK)):
        translation = tuple(a-b for a,b in zip(point, mats[parent][12:15]))
        bones.extend(struct.pack('<4B5f',index,parent,index,0,170,math.dist(translation,(0,0,0)),*translation))
        local = list(mats[0])
        local[12:15] = translation
        mats.append(local)
        ib = list(inv[0])
        ib[12:15] = [a-b for a,b in zip(ib[12:15],point)]
        inv.append(ib)
    remap = bytearray(m['remap'])
    remap[3:6] = bytes((3,4,5))
    skeleton = bones + b''.join(struct.pack('<16f',*mat) for mat in mats+inv) + remap
    stream, indices = bytearray(), []
    mesh = m['mesh_list'][2]
    template = m['vb'][mesh['streamOff']:mesh['streamOff']+36]
    def ring(point, side, up, radius, joint):
        ids = []
        for i in range(8):
            theta = math.tau*i/8
            normal = [a*math.cos(theta)+b*math.sin(theta) for a,b in zip(side,up)]
            coords = [v+radius*n for v,n in zip(point,normal)]
            vertex = bytearray(template)
            struct.pack_into('<4h',vertex,0,*[round((v-b)*32767/inv[0][0]) for v,b in zip(coords,m['aabb'])],0)
            struct.pack_into('<3b',vertex,8,*[round(n*126) for n in normal])
            struct.pack_into('<2e',vertex,16,0,joint)
            struct.pack_into('<2e',vertex,20,.52+.04*math.cos(theta),.45+.04*math.sin(theta))
            ids.append(len(stream)//36)
            stream.extend(vertex)
        return ids
    def connect(a,b):
        indices.extend([v for i in range(9) for v in (a[i%8],b[i%8])]+[65535])

    # A rigid center moves with the palm. The two supports join it to
    # the riser, with their outside rings attached to the fixed bow.
    last = None
    for pt,r,j in (((0,13,5),2.6,0),((PALM[0],PALM[1]+6,PALM[2]),2.8,4),
                   ((PALM[0],PALM[1]-6,PALM[2]),2.8,4),((0,-13,6),2.6,0)):
        row = ring(pt,(1,0,0),(0,0,1),r,j)
        if last is not None: connect(last,row)
        last = row
    count=len(stream)//36
    desc=bytearray(mesh['raw'])
    struct.pack_into('<HHI',desc,0,61439,count,0xff000000)
    struct.pack_into('<I',desc,16,len(m['vb']))
    struct.pack_into('<II',desc,24,m['indices'],len(indices)-1)
    struct.pack_into('<H',desc,38,8)
    struct.pack_into('<H',desc,42,count-1)
    header=bytearray(data[:o['bones']])
    struct.pack_into('<HH',header,6,6,8)
    struct.pack_into('<II',header,12,m['vertices']+count,m['indices']+len(indices))
    struct.pack_into('<I',header,24,len(m['vb'])+len(stream))
    delta=len(skeleton)-(o['groups']-o['bones'])
    for pos,key in ((40,'groups'),(44,'materials'),(48,'meshes'),(52,'vb'),(56,'ib')):
        struct.pack_into('<I',header,pos,o[key]+delta+(48 if pos>=52 else 0)+(len(stream) if pos==56 else 0))
    struct.pack_into('<I',header,60,m['dataEnd']+delta+48+len(stream)+2*len(indices))
    end=o['meshes']+7*48
    result=(header+skeleton+data[o['groups']:end]+desc+data[end:o['ib']]+stream+
            m['ib']+struct.pack('<'+'H'*len(indices),*indices)+data[o['ib']+len(m['ib']):])
    parsed=mod.parse(result)
    assert parsed['mesh_list'][-1]['numVertices']==count and parsed['bone_list'][3]['parent']==2
    return bytes(result)




