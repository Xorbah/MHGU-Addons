"""Build an exact-release, experimental Magnet Spike + DE runtime integration.

Inputs are pinned release ZIPs and the verified original main. This is not a
general-purpose mod merger. It preserves the two runtime implementations and
adds a small compiled ARM bridge. Tonfa is NOT implemented by this test package.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import zipfile
from audit_mods import records
from bind_gu import ROOT, MAIN_SHA, require, sha
import nso

DE_SHA='1648a33613bf60ef744669560ffbecde42f332ea554581493b69006c0729164a'
MS_SHA='acbc3ea8ff0a217d09ce62faefebccc310b3e5155706420c0a99933d51b2f071'
GAP=0x2715000
DE_SPAN=0x200000
BRIDGE=0x53e60
PATCH='FB08F1D20FD1204FE7070672777F869B.ips'
SITES={'file_id':0x152960,'set_action':0x76154,'text':0xb83c48,
       'level':0x13ed08,'sound_file':0x4ea0dc,'base':0x13c208,'base_find':0x13eef8}


def u32(data,off): return struct.unpack_from('<I',data,off)[0]
def put32(data,off,value): struct.pack_into('<I',data,off,value&0xffffffff)
def aligned(value): return (value+4095)&~4095


def package(path):
    with zipfile.ZipFile(path) as z:
        files={}
        for n in z.namelist():
            if '/exefs/' in n or '/romfs/' in n:
                rel=n.split('/',1)[1]
                if not n.endswith('/'):
                    require('..' not in Path(rel).parts,'Invalid package path')
                    require(rel not in files,'Duplicate package path')
                    files[rel]=z.read(n)
        return files


class NSO:
    def __init__(self,raw):
        self.raw=raw
        self.image,segs,self.bss=nso.flat(raw)
        self.image=bytearray(self.image)
        self.segs=[(off,size) for off,size,data in segs]
        self.size=aligned(self.segs[2][0]+self.segs[2][1]+self.bss)
        mod=u32(self.image,4)
        require(self.image[mod:mod+4]==b'MOD0','No module header')
        dyn=mod+u32(self.image,mod+4)
        self.tags={}
        for off in range(dyn,len(self.image),8):
            tag,val=struct.unpack_from('<II',self.image,off)
            if not tag: break
            self.tags[tag]=val
        self.rels=[struct.unpack_from('<II',self.image,self.tags[17]+i)
                   for i in range(0,self.tags[18],8)]
        require(all(info==23 for off,info in self.rels),'Expected only symbol-free R_ARM_RELATIVE')

    def serialize(self,text_size=None,bss=None):
        h=bytearray(self.raw[:256]);body=bytearray()
        put32(h,12,u32(h,12)&~7)
        for i,(off,size) in enumerate(self.segs):
            if i==0 and text_size is not None: size=text_size
            data=bytes(self.image[off:off+size])
            require(len(data)==size,'Segment outside image')
            put32(h,0x10+16*i,256+len(body));put32(h,0x18+16*i,size)
            put32(h,0x60+4*i,size)
            h[0xa0+32*i:0xc0+32*i]=hashlib.sha256(data).digest()
            body+=data
        if bss is not None: put32(h,0x3c,bss)
        h[0x40:0x60]=hashlib.sha256(body+h[0x3c:0x40]).digest()
        result=bytes(h+body)
        _,segs,_,_=nso.parse(result)
        require(all(hashlib.sha256(d).digest()==result[0xa0+32*i:0xc0+32*i]
                    for i,(_,_,d) in enumerate(segs)),'NSO roundtrip failed')
        return result


def arm_immediate(word):
    value=word&255;rot=2*((word>>8)&15)
    return ((value>>rot)|(value<<(32-rot)))&0xffffffff if rot else value


def encode_immediate(value):
    for rot in range(16):
        s=2*rot
        n=((value<<s)|(value>>(32-s)))&0xffffffff if s else value
        if n<256:return (rot<<8)|n
    raise ValueError(f'Unencodable ARM immediate {value:#x}')


def branch_target(word,pc):
    require(word&0x0e000000==0x0a000000,'Expected ARM branch')
    imm=word&0xffffff
    if imm&0x800000:imm-=0x1000000
    return pc+8+imm*4


def branch(pc,target,link=False):
    delta=target-pc-8
    require(delta%4==0 and -0x2000000<=delta<0x2000000,'ARM branch out of range')
    return (0xeb000000 if link else 0xea000000)|((delta//4)&0xffffff)


def hooks(module,patch):
    words={a-256:u32(b,0) for a,b in records(patch) if len(b)==4}
    out={}
    for name,site in SITES.items():
        if site not in words:continue
        w=words[site]
        require(w&0xfffff000==0xe28ff000,'Unexpected hook instruction')
        window=site+8+arm_immediate(w)-GAP
        tramp=branch_target(u32(module.image,window),window)
        calls=[a for a in range(tramp,tramp+40,4) if u32(module.image,a)>>24==0xeb]
        require(len(calls)==1,'Ambiguous trampoline call')
        out[name]={'site':site,'window':window,'trampoline':tramp,'callsite':calls[0],
                   'callback':branch_target(u32(module.image,calls[0]),calls[0])}
    return out


def elf_text_symbols(data):
    require(data[:5]==b'\x7fELF\x01','Expected ELF32')
    sh=u32(data,32);size,n,strings=struct.unpack_from('<HHH',data,46)
    sections=[struct.unpack_from('<10I',data,sh+i*size) for i in range(n)]
    s=sections[strings];names=data[s[4]:s[4]+s[5]]
    text=None;syms={}
    for s in sections:
        name=names[s[0]:].split(b'\0',1)[0]
        if name==b'.text':text=(s[3],data[s[4]:s[4]+s[5]])
        if s[1]==2:
            t=sections[s[6]];sn=data[t[4]:t[4]+t[5]]
            for off in range(s[4],s[4]+s[5],s[9]):
                name,value,_,_,_,_=struct.unpack_from('<IIIBBH',data,off)
                syms[sn[name:].split(b'\0',1)[0].decode()]=value
    require(text is not None,'ELF has no text')
    return text,syms


def build(de_path,ms_path,main,zig,output,starter_name=False):
    require(sha(de_path.read_bytes())==DE_SHA,'Wrong DE release')
    require(sha(ms_path.read_bytes())==MS_SHA,'Wrong MS release')
    require(sha(main.read_bytes())==MAIN_SHA,'Wrong game executable')
    require(not output.exists(),'Use a new output folder')
    de_files,ms_files=package(de_path),package(ms_path)
    de,ms=NSO(de_files['exefs/subsdk1']),NSO(ms_files['exefs/subsdk1'])
    require(de.size==0x1f1000 and ms.size==0x7f000,'Unexpected module sizes')
    dh,mh=hooks(de,de_files['exefs/'+PATCH]),hooks(ms,ms_files['exefs/'+PATCH])
    expected_de={'file_id':0x775c,'set_action':0x1e318,'text':0x99a8}
    expected_ms={'file_id':0x1748,'set_action':0x2d08,'text':0x16c4,'level':0x4950,'sound_file':0x70f4}
    if starter_name: expected_ms.update(base=0x458c,base_find=0x494c)
    require(all(dh[k]['callback']==v for k,v in expected_de.items()),'DE callback changed')
    require(all(mh[k]['callback']==v for k,v in expected_ms.items()),'MS callback changed')
    output.mkdir(parents=True)
    build_dir=output/'build';build_dir.mkdir()
    symbols={**{'de_'+k:v for k,v in expected_de.items()},
             **{'ms_'+k:DE_SPAN+v for k,v in expected_ms.items()}}
    if starter_name: symbols['fw_starter_vtable']=DE_SPAN+0x7f000
    link=build_dir/'bridge.ld'
    link.write_text('\n'.join(f'{k} = 0x{v:x};' for k,v in symbols.items())+
        f'\nSECTIONS {{ . = 0x{DE_SPAN+BRIDGE:x}; .text : {{ *(.text) }} /DISCARD/ : {{ *(.ARM.exidx*) *(.comment) *(.note*) }} }}\n')
    obj,elf=build_dir/'bridge.o',build_dir/'bridge.elf'
    common=[str(zig),'cc','-target','arm-freestanding-eabihf','-mcpu=cortex_a57','-marm']
    if starter_name: common+=['-DFF_STARTER_NAME']
    subprocess.run(common+['-c',str(ROOT/'module/test_bridge.S'),'-o',str(obj)],check=True,capture_output=True)
    subprocess.run(common+['-nostdlib','-Wl,-T,'+str(link),'-Wl,-e,fw_file_id',str(obj),'-o',str(elf)],check=True,capture_output=True)
    (address,code),built=elf_text_symbols(elf.read_bytes())
    require(address==DE_SPAN+BRIDGE,'Unexpected bridge address')
    require(BRIDGE+len(code)<=0x54000,'Bridge exceeds padding')
    require(not any(ms.image[BRIDGE:0x54000]),'Bridge padding is occupied')
    ms.image[BRIDGE:BRIDGE+len(code)]=code
    redirects=[('file_id','fw_file_id'),('set_action','fw_set_action'),('text','fw_text_loaded'),('level','fw_starter_level')]
    if starter_name: redirects += [('base','fw_starter_base'),('base_find','fw_starter_base')]
    for name,target in redirects:
        site=mh[name]['callsite']
        put32(ms.image,site,branch(site,built[target]-DE_SPAN,True))
    # Relocate original main references for MS's second-module position. Internal
    # relative pointers stay unchanged; the loader supplies the actual MS base.
    rebased=[]
    for off,info in ms.rels:
        value=u32(ms.image,off)
        if value<ms.size:continue
        require((value+GAP)&0xffffffff < 0x2147000,'Unknown external relocation')
        put32(ms.image,off,value-DE_SPAN);rebased.append(off)
    require(len(rebased)==35,'Unexpected external reference count')
    # Four verified MOVW instructions implement producer and consumer of the
    # two sound IDs. The signed subtraction constant is -(first sound ID + 2).
    changes=[(0x1704,0xa00,0xb40),(0x171c,0xa00,0xb40),(0x176c,0xf5fe,0xf4be),(0x17a4,0xa00,0xb40)]
    for off,old,new in changes:
        w=u32(ms.image,off)
        require(w&0x0ff00000==0x03000000 and (((w>>16)&15)<<12 | (w&0xfff))==old,'Sound instruction mismatch')
        put32(ms.image,off,(w&~0x000f0fff)|((new>>12)<<16)|(new&0xfff))
    # Merge exact main patches, replacing only the three explicitly composed
    # overlaps. MS's window is moved by an aligned 2 MiB, keeping ADD-PC encodable.
    merged={};owners={}
    for a,b in records(de_files['exefs/'+PATCH]):
        for i,v in enumerate(b):merged[a+i]=v;owners[a+i]='de'
    literals={0x6f2da8,0x6f2b1c,0x6f29ac,0x5933f8}
    conflicts=[];moved=[]
    for a,b in records(ms_files['exefs/'+PATCH]):
        require(len(b)==4,'Unexpected MS patch size')
        site=a-256;w=u32(b,0)
        if w&0xfffff000==0xe28ff000:
            target=site+8+arm_immediate(w)-GAP
            require(0<=target<ms.segs[0][1],'MS hook target outside code')
            w=0xe28ff000|encode_immediate(arm_immediate(w)+DE_SPAN)
            moved.append(site)
        elif site in literals:w=(w+DE_SPAN)&0xffffffff
        new=struct.pack('<I',w)
        if any(a+i in merged and merged[a+i]!=v for i,v in enumerate(new)):
            require(site in {SITES[k] for k in expected_de},'Unexpected executable patch conflict')
            conflicts.append(site)
        for i,v in enumerate(new):merged[a+i]=v;owners[a+i]='ms'
    require(set(conflicts)=={SITES[k] for k in expected_de},'Shared hook set differs')
    ips=bytearray(b'IPS32')
    positions=sorted(merged);i=0
    while i<len(positions):
        start=positions[i];blob=bytearray([merged[start]]);i+=1
        while i<len(positions) and positions[i]==start+len(blob) and len(blob)<65535:
            blob.append(merged[positions[i]]);i+=1
        ips+=struct.pack('>IH',start,len(blob))+blob
    ips+=b'EEOF'
    moddir=output/('Frontier-Weapons-MS-Test-02' if starter_name else 'Frontier-Weapons-MS-Test-01')
    (moddir/'exefs').mkdir(parents=True)
    # DE code/data are identical. Only unreferenced tail BSS is enlarged so its
    # allocated span is an exact multiple of the hook window's 256 KiB unit.
    de_out=de.serialize(bss=DE_SPAN-de.segs[2][0]-de.segs[2][1])
    if starter_name:
        # Reserve private table storage after the original complete allocation.
        # Update NSO and MOD0 BSS ends consistently; no existing field moves.
        mod=u32(ms.image,4)
        put32(ms.image,mod+12,0x80000-mod)
    ms_out=ms.serialize(text_size=0x54000,
        bss=0x80000-ms.segs[2][0]-ms.segs[2][1] if starter_name else None)
    (moddir/'exefs/subsdk1').write_bytes(de_out)
    (moddir/'exefs/subsdk2').write_bytes(ms_out)
    (moddir/'exefs'/PATCH).write_bytes(ips)
    combined={k:v for k,v in de_files.items() if k.startswith('romfs/')}
    for path,data in ms_files.items():
        if not path.startswith('romfs/'):continue
        require(path not in combined or combined[path]==data,'Conflicting RomFS resource')
        combined[path]=data
    for path,data in combined.items():
        p=moddir/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    report={'experimental':True,'ingame_tested':False,'tonfa_implemented':False,
            'mod_folder':moddir.name,'starter_name_override':starter_name,
            'starter_vtable_offset':0x7f000 if starter_name else None,
            'target_recomp':'0.20.5','de_version':'3.1.1','ms_source_release':'beta.7.5',
            'input_hashes':{'de':DE_SHA,'ms':MS_SHA,'main':MAIN_SHA},
            'de_span':DE_SPAN,'ms_span':0x80000 if starter_name else ms.size,'main_gap':GAP,'bridge_offset':BRIDGE,'bridge_bytes':len(code),
            'callbacks':{'de':dh,'ms':mh},'bridge_symbols':{k:v-DE_SPAN for k,v in built.items() if k.startswith('fw_')},
            'rebased_main_relocations':rebased,'retargeted_hook_sites':moved,'composed_patch_sites':conflicts,
            'sound_changes':changes,'romfs_files':len(combined),
            'runtime_files':{p.name:sha(p.read_bytes()) for p in (moddir/'exefs').iterdir()},
            'limitations':['No full-game launch in this environment','Tonfa runtime absent',
                'Upstream MS moveset tuning retained; starter raw only corrected to 60/80/90',
                'Existing MS smithy progression retained beyond LV3; new-save starter insertion not implemented',
                'DE 3.1.1 monster/map assets remain supplied by the existing DE installation',
                'Must load after DE 3.1.1, with no other executable/weapon mods']}
    (output/'build_report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('de','ms','main','zig','output'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--starter-name',action='store_true',help='Build MS Test 02 with the private starter name table')
    a=p.parse_args()
    result=build(a.de,a.ms,a.main,a.zig,a.output,a.starter_name)
    print(json.dumps({k:result[k] for k in ('bridge_bytes','romfs_files','ingame_tested','tonfa_implemented')},indent=2))
