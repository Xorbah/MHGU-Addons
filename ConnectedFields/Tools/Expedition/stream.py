"""Put small terrain mip chains in the ARC. Page original BC blocks from a private file."""
from field import *
import tex, re, hashlib
INDEX=struct.Struct('<QQ8I')
def sample(data):
    # Same content identifier as the 0.22.2 texture backend.
    h=1469598103934665603
    for byte in data[::max(1,len(data)//4096)]:
        h=((h^byte)*1099511628211)&0xffffffffffffffff
    return h^len(data)

def unpack(b):
    h=tex.parse(b)
    layout=tex.gu_layout(h['width'],h['height'],h['mips'],tex.FMT_GU[h['fmt']])
    assert h['offsets']==[x[4] for x in layout]
    return h,layout

def make_small(b):
    h,layout=unpack(b)
    w=h['width'];z=h['height'];m=h['mips'];fmt=h['fmt']
    skip=2 if min(w,z)>=512 else 1
    W=w>>skip;H=z>>skip;levels=m-skip
    proxy=tex.gu_layout(W,H,levels,tex.FMT_GU[fmt])
    if any(a[:4]!=b[:4] for a,b in zip(layout[skip:],proxy)):return None
    raw=h['data'][layout[skip][4]:]
    assert len(raw)==sum(l[-1] for l in proxy)
    bnew=tex.gu_header(W,H,levels,fmt,[l[4] for l in proxy],len(raw),h['unk1'])+raw
    # GU omits the last level of a multi-level TEX when it creates the NVN image.
    return (sample(raw[:proxy[-1][4]]),W,H,levels-1,fmt),bnew,h,layout

def stream(rows):
    folder=LAB/'engine_modules/CircularHUD'
    if any(i<0 or i>=32 for i in ROOMS):
        raise ValueError('Room number cannot fit in the 32-bit stream mask')
    folder.mkdir(parents=True,exist_ok=True)
    tmp=folder/'frontier.tmp'
    target=folder/'frontier.bin'
    items={};skip=set()
    for i,(name,t,b) in enumerate(rows):
        if t!=TEX or len(b)<100000 or b[12]!=1 or b[13] not in (19,23,25,31) or (b[8]&63)<5:continue
        match=re.search(rf'{MAP.stem}a(\d\d)'+LIGHT,name)
        if not match:continue
        room=int(match[1])
        if room==1:continue   # Includes the shared materials for every path.
        ret=make_small(b)
        if ret is None:continue
        key,sm,h,layout=ret
        if key in items:
            if b!=rows[items[key][0][0]][2]:skip.add(key)
            items[key][0].append(i);items[key][1]|=1<<room
        else:items[key]=[[i],1<<room,sm,h,layout]
    for k in skip:del items[k]
    table=[];removed=0
    with tmp.open('wb') as stream:
        stream.write(struct.pack('<4sI',b'JF02',len(items))+bytes(INDEX.size*len(items)))
        for key,(ids,mask,sm,h,layout) in sorted(items.items()):
            start=stream.tell()
            for w,z,size,bh,offset,n in layout:
                stream.write(tex.deswizzle(h['data'][offset:offset+n],w,z,size,bh).tobytes())
            table.append(INDEX.pack(key[0],start,stream.tell()-start,h['width'],h['height'],h['mips'],h['fmt'],mask,key[1],key[2]))
            for idx in ids:
                name,t,b=rows[idx];removed+=len(b)-len(sm)
                rows[idx]=(name,t,sm)
        stream.seek(8)
        stream.write(b''.join(table))
    tmp.replace(target)
    report=dict(entries=len(table),archive_payload_saved=removed,sidecar_bytes=target.stat().st_size,
                sha256=hashlib.file_digest(target.open('rb'),'sha256').hexdigest())
    (LAB/'stream.json').write_text(json.dumps(report,indent=2))
    print(report,flush=True)
