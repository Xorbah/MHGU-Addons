"""Native gameplay records for the combined field, GU 1.4.0."""
from field import *
IPS, ESL = 0x52776ab1,0x32ca92f8

def moved(record,area,offset):
    r=bytearray(record)
    xyz=point(struct.unpack_from('<3f',r,offset),area)
    struct.pack_into('<3f',r,offset,*xyz)
    return r

def departure(s):
    # The game creates wildlife only after a real room entry. Use the stock
    # preparation room as a short bootstrap and place its arrival at the tent.
    gate=next(r for r in s['sec'][1] if r[17]==1)
    struct.pack_into('<3f',gate,4,1510.,-450.,-201.)
    struct.pack_into('<ff',gate,20,750.,1600.)
    return sis.write(s)

def camp(s):
    s['sec'][1]=[]
    s['head']=struct.pack('<3f',*point(np.array([1778,-53,228]),0))+s['head'][12:]
    for r in s['sec'][2]:
        if r[17]==0:struct.pack_into('<3f',r,4,-2738.,385.,8518.)
    points=[]
    for r in info(0)['sec'][0]:
        if r[16] not in (0,1,2):continue
        m=moved(r,0,4)
        struct.pack_into('<H',m,18,(struct.unpack_from('<H',m,18)[0]-16384)&65535)
        points.append(m)
    assert len(points)==3
    s['sec'][0]=points+s['sec'][0]
    return sis.write(s)

def gathering(b, *, write_report=True):
    # rItemPopSet v0x2003. Preserve the paired random tables and the item list IDs.
    assert b[:4]==b'IPS\0' and struct.unpack_from('<II',b,4)==(0x2003,len(ROOMS))
    fixed=struct.unpack_from('<I',b,24)[0]
    data=b[52:52+fixed]
    rows=[];report=[]
    for area in ROOMS:
        start,count=struct.unpack_from('<II',data,area*8)
        for k in range(count):
            r=data[start+36*k:start+36*(k+1)]
            # Flag-dependent airship and quest marker records belong to the host room.
            if area!=1 and r[31]>=37:continue
            m=moved(r,area,4)
            rows.append(m)
            report.append(dict(area=area,list=m[0],icon=m[31],xyz=list(struct.unpack_from('<3f',m,4))))
    assert len(rows)==37,len(rows)
    if write_report:
        (LAB/'gathering.json').write_text(json.dumps(report,indent=2))
    else:
        assert json.loads((LAB/'gathering.json').read_text())==report
    first=b''.join(struct.pack('<II',8*len(ROOMS)+(36*len(rows) if i>1 else 0),len(rows) if i==1 else 0) for i in ROOMS)+b''.join(rows)
    header=bytearray(b[:52])
    for off in (12,24,28,40):
        struct.pack_into('<I',header,off,struct.unpack_from('<I',b,off)[0]+len(first)-fixed)
    return bytes(header)+first+b[52+fixed:]

def fauna(b):
    # Keep a representative subset within the normal room's native actor budget.
    assert b[:8]==b'esl\0\2\0\0\0'
    offsets=struct.unpack_from('<14I',b,8)
    chosen=(1,2,3,4,6,7,8) if offsets[0] else (2,3,4,6,7,8,10)
    chunks={};animals=[];metadata=[]
    for area,off in enumerate(offsets,1):
        if not off:continue
        assert b[off:off+4]==b'ESD\0'
        n=struct.unpack_from('<H',b,off+8)[0]
        chunks[area]=b[off:off+10+n*36]
        if area in chosen and n:
            r=moved(b[off+10:off+46],area,12)
            r[5]=1
            if r[4]==area:r[4]=1
            animals.append(r)
            metadata.append(dict(area=area,id=struct.unpack_from('<H',r)[0],xyz=list(struct.unpack_from('<3f',r,12))))
    # Some native night quests omit Area 1 or 11. Keep sparse slot numbers and
    # take the record header from an existing population when adding the host.
    assert len(animals)==7 and len(b)==64+sum(map(len,chunks.values()))
    base=chunks.get(1,next(iter(chunks.values())))
    chunks[1]=base[:8]+struct.pack('<H',len(animals))+b''.join(animals)
    result=bytearray(b[:8]+bytes(56))
    for area,c in sorted(chunks.items()):
        struct.pack_into('<I',result,8+(area-1)*4,len(result))
        result+=c
    return bytes(result),metadata

def large_start(b,quest):
    # Preserve the native heading. The night hunt starts in Area 3 and the
    # two night Great Maccao quests in Area 5. Positions are relative to Area 1.
    room,yaw,x,y,z=struct.unpack_from('<I4f',b,12)
    if quest in (303,723,10106):
        assert room==(3 if quest==303 else 5)
        pos=point([x,y,z],room)
        return b[:12]+struct.pack('<I4f',1,yaw,*pos)
    assert room==5
    return b[:12]+struct.pack('<I4f',1,-90.,4000.,-289.,2710.)

def quests(quest_ids=QUESTS):
    for q in quest_ids:
        quest=GAME/f'loc/arc/quest/q{q:07}.arc'
        rows=entries(quest);changed=[]
        for i,(n,t,b) in enumerate(rows):
            if t==0x2553701d and n.endswith('b_m01em066_00' if q==303 else 'b_m01em085_00'):
                assert len(b)==32
                rows[i]=(n,t,large_start(b,q))
                changed.append('large')
            elif t==ESL and f'z_m01{LIGHT}_' in n:
                b,animals=fauna(b)
                rows[i]=(n,t,b)
                (LAB/f'fauna-{q}.json').write_text(json.dumps(animals,indent=2))
                changed.append('small')
        assert changed==(['small'] if q==201 else ['large','small'])
        write_archive(quest,rows)

def refresh():
    # Retain the already built collision when iterating on gameplay records.
    files={(n,t):b for n,t,b in entries(OUT/MAP.relative_to(GAME))}
    rows=[]
    for n,t,b in mapfiles():
        if t==IPS and n.endswith('m01d'):b=gathering(b)
        if t==0x65375d5 and 'm01a00d' in n:b=departure(sis.parse(b))
        if t==0x65375d5 and 'm01a01d' in n:b=camp(sis.parse(b))
        if t==sbc.T_SBC:b=files[n,t]
        rows.append((n,t,b))
    write_archive(MAP,rows)
    quests()
if __name__=='__main__':refresh()
