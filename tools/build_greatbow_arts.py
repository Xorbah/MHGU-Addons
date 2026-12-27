"""Install Greatbow Art ranks and draw motions into a copy of the Ironroot profile."""
import argparse
import struct
from pathlib import Path
from build_ironroot import append_entry
from build_greatbow_motion import arcpack, lmt, lmtcodec, msmot, ease, tilted, FRAMES, FULL_DRAW, PLANT_FRAMES, DRAW_FRAMES

ARTS = (
    ("Heavenfall", (550,675,800), "Send a greatarrow overhead.\r\nThe falling hit deals double\r\npart damage.", "Allow room for the arrow to rise.\r\nThe falling shot deals double part\r\ndamage. Rank increases impact power."),
    ("Siegebreaker", (600,725,850), "Loose a piercing greatarrow.\r\nLine up multiple parts for\r\nmaximum damage.", "Aim along the monster's body.\r\nLater hits deal less damage.\r\nCoating applies once per arrow."),
    ("Dragonstake", (500,625,750), "Embed an explosive barb.\r\nIt bursts after 1.5 seconds.", "The barb follows the struck monster.\r\nBoth the shot and the delayed blast\r\nbecome stronger at higher ranks."),
)

def rows(data):
    assert len(data)==8+192*25 and struct.unpack_from('<I',data,4)[0]==192
    result=bytearray(data)
    for j,(_,costs,_,_) in enumerate(ARTS):
        for rank,cost in enumerate(costs):
            key=71+3*j+rank
            p=8+25*key
            assert struct.unpack_from('<III',data,p)==(key,1500,31+j)
            # Retain the vacant group's ID so two ranks cannot be stacked.
            result[p:p+25]=data[8+25*(131+rank):8+25*(132+rank)]
            struct.pack_into('<III',result,p,key,cost,31+j)
            struct.pack_into('<Hf',result,p+19,cost+300,3.5*(cost+300))
    return bytes(result)

def text(data):
    assert struct.unpack_from('<II',data,24)==(768,0)
    strings=data[55:].split(b'\0')
    assert len(strings)==769
    for j,(title,costs,short,long) in enumerate(ARTS):
        for rank,cost in enumerate(costs):
            i=4*(71+3*j+rank)
            assert strings[i]==b'@'
            name=title+' '+'I'*(rank+1)
            unlock=("Upgrade for Rank II.", "Lv 2 or first insect upgrade.", "Lv 3 or final evolution.")[rank]
            strings[i:i+4]=[t.encode() for t in (name,name,short,long+'\r\n'+unlock)]
    out=bytearray(data[:55])+b'\0'.join(strings)
    struct.pack_into('<I',out,32,len(out)-55)
    return bytes(out)

def motions(body):
    # Retain the planted lower body and the positions of both hands.
    # Change the pace of the pull, anticipation, chest and shoulder angles.
    definitions={}
    for kind in range(3):
        tracks=[]
        for slot,frames,_,t in lmtcodec.tracks(body):
            if slot!=254:continue
            assert frames==FRAMES
            keys=lmtcodec.decode(t['type'],t['buf'],t['ref'],t['bounds'])
            bone,usage=t['bone'],t['usage']
            seq=[]
            for f in range(frames):
                u=min(1,max(0,(f-PLANT_FRAMES)/DRAW_FRAMES))
                # High lift, low drive, double pull with a hitch before seating.
                travel=(u**.76,u**1.45,.48*ease(u/.45)+.52*ease((u-.54)/.46))[kind]
                v=lmtcodec.sample(keys, f if f<=PLANT_FRAMES else PLANT_FRAMES+DRAW_FRAMES*travel)
                if usage==0:
                    pose=({1:(1,0,0,-20),2:(1,0,0,-8),3:(1,0,0,-12)},
                          {1:(1,0,0,12),2:(0,1,0,-9),3:(1,0,0,-6)},
                          {1:(0,1,0,9),2:(0,1,0,-16),3:(1,0,0,5)})[kind].get(bone)
                    if pose:
                        weight=(ease(u/.7),ease(u/.45),ease(u/.36)*(1-.65*ease((u-.48)/.35)))[kind]
                        v=tilted(v,pose[:3],pose[3]*weight)
                seq.append(v)
            tracks.append((msmot.rot_track if usage in (0,3) else msmot.vec_track)(bone,usage,seq))
        assert tracks
        definitions[247+kind]=dict(frames=FRAMES,loop=FULL_DRAW,end=(0,0,0),tracks=tracks,
                                  events=msmot.gu_events(body,lmt.anims(body)[254]))
    encoded=msmot.lmt_bytes(definitions)
    assert msmot.check(encoded)
    return lmt.splice(body,encoded,[(k,k) for k in definitions])

def build(src,dst):
    assert src.resolve()!=dst.resolve()
    icons=Path('Tonfa Equipment Icon/romfs/nativeNX')
    for path,key,fn in [('loc/arc/resident.arc',rb'table\hunterArtsData',rows),
                        ('eng/arc/resident_eng.arc',rb'eng\table\hunterArtsData_eng',text)]:
        append_entry(src/icons/path,dst/icons/path,key,fn)
    path=Path('Greatbow Animation/romfs/nativeNX/arc/player/quest/w10.arc')
    entries=arcpack.read((src/path).read_bytes())[1]
    new=[(n,k,motions(d) if n==r'player\mot\w10\w10' else d) for n,k,d in entries]
    assert new!=entries
    data=arcpack.build(new)
    assert arcpack.read(data)[1]==new
    (dst/path).parent.mkdir(parents=True,exist_ok=True)
    (dst/path).write_bytes(data)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('source','destination'):parser.add_argument(key,type=Path)
    args=parser.parse_args()
    build(args.source,args.destination)

