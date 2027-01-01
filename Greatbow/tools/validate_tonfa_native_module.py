"""Execute composed native lookup paths against actual GU ARM instructions.

Resource-manager rows are fixtures decoded from the supplied game tables.
This is not a full game launch. Existing MS-only paths are not gameplay-tested.
"""
import argparse,json,struct
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE
from unicorn.arm_const import *
from build_test_addon import NSO,GAP,DE_SPAN,u32,put32,branch
from bind_gu import ROOT,require,sha,read_arc,read_table,MAIN_SHA
from audit_mods import records
import nso

def main_relocate(raw,base):
    flat,segs,bss=nso.flat(raw);b=bytearray(flat)
    mod=u32(b,4);dyn=mod+u32(b,mod+4);tags={}
    for at in range(dyn,len(b),8):
        t,v=struct.unpack_from('<II',b,at)
        if not t:break
        tags[t]=v
    count=0;ignored={}
    for at in range(tags[17],tags[17]+tags[18],8):
        off,info=struct.unpack_from('<II',b,at)
        if info==23:put32(b,off,u32(b,off)+base);count+=1
        else:ignored[str(info&255)]=ignored.get(str(info&255),0)+1
    return b,count,ignored

def validate(build,baseline,main,resident,report,generated=None):
    generated=generated or ROOT/'generated'
    r=json.loads((build/'build_report.json').read_text());br=json.loads((baseline/'build_report.json').read_text())
    moddir=baseline/br['mod_folder'];raw=main.read_bytes();require(sha(raw)==MAIN_SHA,'Wrong main')
    native=(build/'subsdk3.integration-only').read_bytes()
    # The shipped Greatbow build predates Gauntlets and Switch Blade. Only
    # select its original icon contract for the exact released binary.
    profile = r.get("greatbow_balance", "control")
    require(profile in ("control", "damage", "velocity", "recovery", "guard", "precision", "handling", "force", "pivot", "recovery25", "guard185", "steadfast", "power", "draw108", "strafe90", "armor90", "emergency90", "final90", "polish95"), "Unknown trial")
    require(profile == "control" or sha(native) == r["nso_sha256"], "Trial image mismatch")
    final90 = profile in ("final90", "polish95")
    affinity_bonus = 10 if final90 else 0

    def shot_power(raw, mv):
        return (raw*mv*(125 if final90 else 100)+5000)//10000

    final_armor = profile in ("armor90", "emergency90", "final90", "polish95")
    passive_guard = profile in ("guard", "guard185")
    charge_ticks = 90 if profile in ("strafe90", "armor90", "emergency90", "final90", "polish95") else 108 if profile == "draw108" else 144
    standard_mv = 190 if profile in ("power", "draw108", "strafe90", "armor90", "emergency90", "final90", "polish95") else 207 if profile == "force" else 180 if profile in ("damage","precision","handling","pivot","recovery25","guard185","steadfast") else 165
    released=sha(native)=='f94bca3825a3678eb6a9c2af5b79212f1e474cc7f1fed2d6dbff9deab0fd03d2'
    tf=NSO(native);ms=NSO((build/'subsdk2.integration-only').read_bytes())
    de=NSO((moddir/'exefs/subsdk1').read_bytes())
    tables={n:d for n,t,d in read_arc(resident.read_bytes())}
    b=read_table(tables['table\\weapon11BaseData'],34)[1]
    levels=[x for x in read_table(tables['table\\weapon11LevelData'],17) if x[4]==1 and 1<=x[5]<=7]
    require(len(levels)==7,'Missing donor levels')
    category_icons = bytes.fromhex('3738393a3b3c3d3e4345443f41427b797a49484a00')
    require(ms.image.count(category_icons)==1, 'Wrong forge category icons')
    require(ms.image[0x14000+13:0x14000+17]==bytes([17,26,12,25]), 'Wrong ranged forge category order')
    checks=['Forge category icons for Bow, Magnet Spike, Tonfa and Greatbow'];traces=[]
    for slide in (0x10000000,0x11000000):
        uc=Uc(UC_ARCH_ARM,UC_MODE_ARM);uc.ctl_set_cpu_model(UC_CPU_ARM_MAX);uc.mem_map(slide,0x2b00000);uc.mem_map(0x20000000,0x100000)
        patched,nrel,ignored=main_relocate(raw,slide)
        for at,blob in records((build/'main.integration-only.ips').read_bytes()):patched[at-256:at-256+len(blob)]=blob
        uc.mem_write(slide,bytes(patched))
        tfbase=slide+r['main_gap'];msbase=slide+GAP+DE_SPAN
        for module,at in ((de,slide+GAP),(ms,msbase),(tf,tfbase)):
            image=bytearray(module.image)
            for off,kind in module.rels: put32(image,off,u32(image,off)+at)
            uc.mem_write(at,bytes(image))
        # Native sEquip fields: DB base at +0x78, DB levels at +0xb0.
        manager,bres,lres,brows,lrows=0x20000000,0x20001000,0x20002000,0x20003000,0x20004000
        uc.mem_write(manager+0x78,struct.pack('<I',bres));uc.mem_write(manager+0xb0,struct.pack('<I',lres))
        uc.mem_write(bres+0x64,struct.pack('<III',2,0,brows))
        uc.mem_write(lres+0x64,struct.pack('<III',8,0,lrows))
        db=bytearray(40);struct.pack_into('<I',db,0,slide+0x173b06c);db[4:28]=b[:24]
        for i in range(5):db[28+i]=b[24+2*i];db[33+i]=b[25+2*i]
        struct.pack_into('<H',db,38,1);uc.mem_write(brows+40,bytes(db))
        lev=bytearray(192)
        for i,entry in enumerate(levels,1):
            # Native DB level vtable on the pinned executable. Its attack method
            # reads the signed raw value from level offset 12.
            struct.pack_into('<I',lev,24*i,slide+0x173b374)
            lev[24*i+4:24*i+21]=entry
        uc.mem_write(lrows,bytes(lev))
        uc.reg_write(UC_ARM_REG_C1_C0_2,0xf00000);uc.reg_write(UC_ARM_REG_FPEXC,0x40000000)
        stack,stop=0x200e0000,0x200f0000
        visited=[]
        def trace(machine,address,size,user):
            if address in (slide+0x13c208,slide+0x13ed08,slide+0x13eef8,
                           tfbase+r['symbols']['ff_native_base'],tfbase+r['symbols']['ff_native_level']):visited.append(hex(address-slide))
        uc.hook_add(UC_HOOK_CODE,trace)
        def call(address,args):
            for reg,val in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),args+[0]*4):uc.reg_write(reg,val)
            for i,reg in enumerate(range(UC_ARM_REG_R4,UC_ARM_REG_R11+1)):uc.reg_write(reg,0xdead0000+i)
            uc.reg_write(UC_ARM_REG_SP,stack);uc.reg_write(UC_ARM_REG_LR,stop)
            uc.emu_start(address,stop,count=200000)
            require(uc.reg_read(UC_ARM_REG_PC)==stop,'Execution did not return')
            require(uc.reg_read(UC_ARM_REG_SP)==stack,'Unbalanced stack')
            for i,reg in enumerate(range(UC_ARM_REG_R4,UC_ARM_REG_R11+1)):require(uc.reg_read(reg)==0xdead0000+i,'Callee register changed')
            return uc.reg_read(UC_ARM_REG_R0)
        # Distinct resource and row storage per native shop table detects
        # aliasing between original weapon categories or the MS provider.
        shop=0x20010000
        if not released:
            # The Art panel uses a different lookup from the eligibility check.
            # Inspect the argument handed to the original localized formatter.
            panel=shop+0x100
            for art in range(192):
                uc.mem_write(panel+0x50,struct.pack('<I',art))
                uc.reg_write(UC_ARM_REG_R4,panel)
                uc.reg_write(UC_ARM_REG_R0,0xdead1000)
                uc.reg_write(UC_ARM_REG_SP,stack)
                uc.mem_write(stack,bytes(4))
                uc.emu_start(slide+0x639820,slide+0x639824,count=64)
                require(uc.reg_read(UC_ARM_REG_PC)==slide+0x639824 and
                        uc.reg_read(UC_ARM_REG_SP)==stack,'Art label continuation')
                name=u32(uc.mem_read(stack,4),0)
                if 71<=art<=79 or art==191:
                    require(uc.mem_read(name,9)==b'Greatbow\0','Greatbow Art panel title')
                else:
                    require(name==0xdead1000,'Original Art panel title changed')
            checks.append(f'{slide:x}: Greatbow restriction label and passthrough across all 192 Art IDs')
        # GU uses unsigned HI for the packed-type range checks, and signed
        # GT for the icon dispatch. Execute the actual patched transitions.
        for site, reg, offset, bound in ((0x57f1b4,UC_ARM_REG_R1,7,14),
                (0x57ea0c,UC_ARM_REG_R0,7,14),(0x57ea54,UC_ARM_REG_R1,7,17),
                (0x57eaf4,UC_ARM_REG_R0,7,14),(0x57eb3c,UC_ARM_REG_R7,7,17),
                (0x2874d4,UC_ARM_REG_R0,7,14),(0x57eed4,UC_ARM_REG_R0,7,14),(0x57f000,UC_ARM_REG_R0,7,14),
                (0x57ef20,UC_ARM_REG_R2,7,17),(0x57f050,UC_ARM_REG_R7,7,17),
                (0x56eb88,UC_ARM_REG_R0,0,21)):
            for kind in range(32):
                value = (kind-offset) & 0xffffffff
                uc.reg_write(reg,value)
                uc.reg_write(UC_ARM_REG_SP,stack)
                uc.emu_start(slide+site,slide+site+4,count=100)
                flags = uc.reg_read(UC_ARM_REG_CPSR)
                if site == 0x56eb88:
                    above = not (flags & (1<<30)) and ((flags>>31)&1) == ((flags>>28)&1)
                else:
                    above = bool(flags & (1<<29)) and not (flags & (1<<30))
                extra = (25,26,28,29) if not released and site == 0x56eb88 else (25,26)
                require(above == (value>bound and kind not in extra), 'Wrong equipment page range')
                require(uc.reg_read(reg)==value,'Range route changed equipment identity')
        icon_by_type = {25:122, 26:123}
        if not released:
            icon_by_type.update({28:125,29:126})
        for kind in range(32):
            icon = icon_by_type.get(kind,patched[0x162e7dc+kind])
            require(call(slide+0x560c5c,[0,kind]) == icon,'Wrong equipment icon')
            if kind != 22:
                require(call(slide+0x560c70,[0,kind,0]) == icon,'Wrong alternate equipment icon')
            for site,table,reverse in ((0x6f8864,0x165000c,False),(0x6eb80c,0x164ff08,False),
                    (0x6fe3dc,0x165000c,True),(0x700610,0x165000c,False),
                    (0x70179c,0x165000c,False),(0x7029e8,0x165000c,False),
                    (0x70b2b4,0x165000c,False)):
                uc.reg_write(UC_ARM_REG_R0,slide+table if reverse else kind)
                uc.reg_write(UC_ARM_REG_R1,kind if reverse else slide+table)
                uc.emu_start(slide+site,slide+site+4,count=100)
                expected = icon_by_type.get(kind,patched[table+kind])
                require(uc.reg_read(UC_ARM_REG_R0)==expected,'Wrong menu icon at '+hex(site))
        for icon,rects in ((122,((320,80,352,112),(464,80,512,128))),
                           (123,((352,64,384,96),(352,976,400,1024))),
                           (125,((288,976,320,1008),(400,976,448,1024))),
                           (126,((320,976,352,1008),(448,976,496,1024))),
                           (121,((368,96,400,128),(416,64,464,112)))):
            if released and icon in (125,126):
                continue
            for size,expected in enumerate(rects):
                call(slide+0x560918,[0,size,icon,shop])
                require(struct.unpack('<4f',uc.mem_read(shop,16))==expected,'Wrong weapon icon rectangle')
        checks.append(f'{slide:x}: page filters and icon lookup for all 32 packed types' +
                      (' (Greatbow release)' if released else ' including Gauntlets and Switch Blade'))
        # Exercise the counter the smithy calls before drawing its page arrows.
        record = 0x2000b000
        for flags in (0x308, 0x8308, 0x310, 0x8048):
            counts = []
            for kind in (18, 25):
                uc.mem_write(record, bytes(36))
                uc.mem_write(record+4, struct.pack('<HH',kind,1))
                counts.append(call(slide+0x57edac,[record,0,flags]))
            require(counts == [2,2],f'Incorrect forge page total for flags {flags:x}: {counts}')
        checks.append(f'{slide:x}: forge page counts for paired weapons')
        for site,reg in ((0x4ad960,UC_ARM_REG_R1),(0x4adc4c,UC_ARM_REG_R0),
                         (0x4adc9c,UC_ARM_REG_R0),(0x4addd0,UC_ARM_REG_R0)):
            for kind in range(32):
                uc.mem_write(shop+0x48,struct.pack('<I',kind))
                uc.reg_write(UC_ARM_REG_R4,shop)
                uc.emu_start(slide+site,slide+site+4,count=100)
                require(uc.reg_read(reg)==(18 if kind==25 else 17 if kind==26 else kind),'Incorrect viewer family')
                require(u32(uc.mem_read(shop+0x48,4),0)==kind,'Viewer changed the equipment record')
        for kind in range(32):
            uc.reg_write(UC_ARM_REG_R0,kind)
            uc.emu_start(slide+0x4af910,slide+0x4af914,count=100)
            require(uc.reg_read(UC_ARM_REG_R0)==(18 if kind==25 else 17 if kind==26 else kind),'Incorrect alternate viewer family')
        checks.append(f'{slide:x}: preview scene, both hand poses and actor classes for all packed types')
        panel = 0x2000a000
        model = shop + 0x2d50
        uc.mem_write(panel + 0x50, struct.pack('<I', model))
        for kind in [25, 18, 12, *range(25), 25]:
            uc.mem_write(shop + 0x5c, struct.pack('<H', kind))
            uc.reg_write(UC_ARM_REG_R0, shop)
            uc.reg_write(UC_ARM_REG_R6, kind)
            uc.reg_write(UC_ARM_REG_SP, stack)
            uc.emu_start(slide + 0x6f8678, slide + 0x6f867c, count=100)
            selector = uc.reg_read(UC_ARM_REG_R1)
            require(selector == (20 if kind == 25 else kind + 2), 'Forge panel selector changed')
            uc.mem_write(model + 13, bytes([selector]))
            uc.reg_write(UC_ARM_REG_R8, panel)
            end = slide + (0x56ea08 if kind == 25 else 0x58b9dc)
            uc.emu_start(slide + 0x58b9d8, end, count=100)
            require(uc.reg_read(UC_ARM_REG_PC) == end, 'Wrong forge title path')
            if kind == 25:
                require(bytes(uc.mem_read(uc.reg_read(UC_ARM_REG_R3), 6)) == b'Tonfa\0', 'Wrong forge title')
                uc.emu_start(uc.reg_read(UC_ARM_REG_LR), slide + 0x58b9e4, count=100)
            require(uc.reg_read(UC_ARM_REG_SP) == stack, 'Forge title unbalanced the stack')
        uc.mem_write(panel + 0x50, struct.pack('<I', panel + 0x100))
        uc.reg_write(UC_ARM_REG_R8, panel)
        uc.emu_start(slide + 0x58b9d8, slide + 0x58b9dc, count=100)
        require(uc.reg_read(UC_ARM_REG_PC) == slide + 0x58b9dc, 'Another panel used the Tonfa title')
        checks.append(f'{slide:x}: Tonfa forge title, original selectors, unrelated panel isolation')
        for i,field in enumerate(range(0x1ecc,0x1f68,4)):
            resource=0x20020000+i*0x100
            rows=0x20030000+i*0x1000
            uc.mem_write(shop+field,struct.pack('<I',resource))
            uc.mem_write(resource+0x64,struct.pack('<III',8,0,rows))
        call(tfbase+r['symbols']['ff_gb_init_processes'],[0x200b5000])
        for getter,site,provider,limit in [(0x6f9658,0x6fc,0x4ae0,1),(0x70153c,0x780,0x4af8,7)]:
            actual=bytes(uc.mem_read(msbase+site,4))
            uc.mem_write(msbase+site,struct.pack('<I',branch(site,provider,True)))
            uc.ctl_remove_cache(msbase+site,msbase+site+4)
            original=[call(slide+getter,[shop,t,0]) for t in range(25)]
            donor=[call(slide+getter,[shop,18,i]) for i in range(limit)]
            uc.mem_write(msbase+site,actual)
            uc.ctl_remove_cache(msbase+site,msbase+site+4)
            require([call(slide+getter,[shop,t,0]) for t in range(25)]==original,'Original smithy route changed')
            require(all(donor) and [call(slide+getter,[shop,25,i]) for i in range(limit)]==donor,'Wrong Tonfa recipes')
            recipes=json.loads((generated/'frontier_tonfa_recipes.json').read_text(encoding='utf8'))
            from build_frontier_tonfa_catalog import FORGES
            roster=json.loads((generated/'frontier_tonfa_roster.json').read_text(encoding='utf8'))
            next_ids={r['id']:[k for k in r['next'] if recipes[k]['upgrade']['verified']] for r in roster}
            starts={}
            end=8
            for key,(equip_id,model) in FORGES.items():
                starts[equip_id]=end
                end+=1+len(next_ids[key])
                pos=equip_id-1 if limit==1 else starts[equip_id]-1
                row=call(slide+getter,[shop,25,pos])
                if limit==1:
                    lv,no=struct.unpack('<HH',uc.mem_read(row+4,4))
                    require((lv,no)==(1,equip_id),'Wrong forge equipment')
                    needs=recipes[key]['forge']['materials']
                    for n,ingredient in enumerate(needs):
                        require(int.from_bytes(uc.mem_read(row+10+2*n,2),'little')==ingredient['gu']
                                and uc.mem_read(row+18+n,1)[0]==ingredient['quantity'],'Wrong forge ingredient')
                else:
                    require(struct.unpack('<HH',uc.mem_read(row+4,4))==(equip_id,1),'Wrong process row')
                    for child in next_ids[key]:
                        row=call(slide+getter,[shop,25,pos+1])
                        require(struct.unpack('<HH',uc.mem_read(row+4,4))==(equip_id,2),'Wrong upgrade')
                        for j,m in enumerate(recipes[child]['upgrade']['materials']):
                            require(int.from_bytes(uc.mem_read(row+8+j*2,2),'little')==m['gu']
                                    and uc.mem_read(row+16+j,1)[0]==m['quantity'],'Incorrect upgrade cost')
            for i in (1+len(FORGES) if limit==1 else end-1,0xffff,0xffffffff):
                require(call(slide+getter,[shop,25,i])==0,'Unverified Tonfa recipe exposed')
            checks.append(f'{slide:x}/{getter:x}: bounded Tonfa recipes, previous results for all 25 existing types')
        # Exercise every registered Frontier MS record using native GS getter layouts.
        # The donor vtable below is a fixture. Name, type and offset all execute
        # the compiled replacement functions at both module relocation addresses.
        for offset,resource in ((0x50,bres),(0x88,lres)):
            uc.mem_write(manager+offset,struct.pack('<I',resource))
        bindings=json.loads((generated/'frontier_magspike_bindings.json').read_text())
        roster=json.loads((generated/'frontier_magspike_roster.json').read_text(encoding='utf8'))
        for weapon in roster:
            family,lv,index,slot=bindings[weapon['id']]
            base=call(slide+0x13c208,[manager,12,family])
            require(tfbase<=base<tfbase+tf.size,'Missing Magnet Spike base')
            vt,id,model=struct.unpack('<IIH',uc.mem_read(base,10))
            require((id,model)==(family,slot),'Magnet Spike model mismatch')
            text=call(u32(uc.mem_read(vt+0xbc,4),0),[base,lv-1])
            name=weapon['name'].replace('・',' ').replace('α','Alpha').replace('β','Beta').encode()+bytes(1)
            require(bytes(uc.mem_read(text,len(name)))==name,'Magnet Spike name mismatch')
            start=call(u32(uc.mem_read(vt+0xe4,4),0),[base])
            require(start+lv-1==index,'Frontier Magnet Spike level mismatch')
            level=call(slide+0x13ed08,[manager,12,index])
            require(bytes(uc.mem_read(level+8,2))==bytes((family,lv)),'Missing Frontier Magnet Spike level')
            require(call(slide+0x70153c,[shop,12,index-1])==0,'Locked MS upgrade exposed')
            if weapon['levels']==100:
                for rank in (2,31,32,33,64,65,96,97,100):
                    page,local=divmod(rank-1,32)
                    handle=family+256*page
                    page_base=call(slide+0x13c208,[manager,12,handle])
                    require(page_base and u32(uc.mem_read(page_base+4,4),0)==handle,'Evolution page mismatch')
                    require(uc.mem_read(page_base+13,1)[0]==min(32,100-32*page),'GU clamps this Evolution rank')
                    page_start=call(u32(uc.mem_read(vt+0xe4,4),0),[page_base])
                    require(page_start+local==index+rank-1,'Incorrect Evolution save level')
                    detail=call(u32(uc.mem_read(vt+0xc0,4),0),[page_base,local])
                    expect=(f'Frontier Evolution level {rank} of 100.'+('\r\nDragon + Poison' if family in (144,147,151) else '')).encode()+bytes(1)
                    require(bytes(uc.mem_read(detail,len(expect)))==expect,'Full Frontier rank label differs')
                    row=call(slide+0x13ed08,[manager,12,index+rank-1])
                    require(bytes(uc.mem_read(row+8,2))==bytes((family,local+1)),'Evolution row mismatch')
        checks.append(f'{slide:x}: Magnet Spike Evolution ranks and saved page boundaries for 40 lines')
        actors,actor,info,zone=0x20070000,0x20071000,0x20075000,0x20076000
        hit=actor+0x3020
        uc.mem_write(slide+0x1885b58,struct.pack('<I',actors))
        uc.mem_write(actors+0x1c,struct.pack('<I',actor))
        uc.mem_write(actor+0x13c4,struct.pack('<I',info))
        uc.mem_write(zone,bytes([100,100,100,20,0,10,30,40,0,0]))
        def supplemental(kind,family,rank):
            uc.mem_write(info+0x1c,struct.pack('<HH',kind+32*(rank-1),family))
            result=call(tfbase+r['symbols']['ff_element_hit'],[manager,hit,actor,zone])
            return struct.unpack('<f',struct.pack('<I',result))[0]
        for kind in range(32):
            if kind not in (12,25):
                require(supplemental(kind,6,2)==0,'Original equipment received extra damage')
        require(abs(supplemental(25,6,2)-20.16)<0.001,'Le Rayon Light calculation differs')
        require(abs(supplemental(25,5,1)-36.96)<0.001,'Elendsflug Darkness calculation differs')
        require(supplemental(12,1,1)==0,'Legacy Magnet Spike received extra damage')
        require(supplemental(12,151+768,4)>0,'Rank 100 Dragon + Poison lost elemental damage')
        uc.mem_write(slide+0x1885b58,bytes(4))
        checks.append(f'{slide:x}: Light, Darkness and Evolution secondary-ailment elemental hit; original equipment bypass')
        tf_bindings=json.loads((generated/'frontier_tonfa_dual_bindings.json').read_text(encoding='utf8'))
        tf_attrs=json.loads((generated/'frontier_tonfa_attributes.json').read_text())
        for k,t in tf_bindings.items():
            ident=t['id']
            row=call(slide+0x13c208,[manager,25,ident])
            require(row and u32(uc.mem_read(row+4,4),0)==ident,'Missing locked Tonfa')
            require(int.from_bytes(uc.mem_read(row+8,2),'little')==t['slot'],'Tonfa hand model differs')
            if k=='42FB':
                tvt=u32(uc.mem_read(row,4),0)
                text=call(u32(uc.mem_read(tvt+0xc0,4),0),[row,0])
                expected=b'Light + Paralysis\r\nFire 70% / Thunder 70%'+bytes(1)
                require(bytes(uc.mem_read(text,len(expected)))==expected,'Missing compound and secondary description')
            level=call(slide+0x13ed08,[manager,25,1024+ident-8])
            require(level and bytes(uc.mem_read(level+8,2))==bytes((ident,1)),'Locked Tonfa level differs')
            require(uc.mem_read(row+21,1)[0]==(5+tf_attrs[k][2] if tf_attrs[k][2] else 0),'Native ailment differs')
            require(not call(slide+0x70153c,[shop,25,1024+ident-9]),'Locked Tonfa upgrade exposed')
        checks.append(f'{slide:x}: all 149 gated Tonfa bindings, status types and models')
        high_slots={t['slot'] for t in tf_bindings.values() if t['slot']>=200}
        for cls in range(1,15):
            for side in (0,1):
                for slot in (4,199,*sorted(high_slots),max(high_slots)+1):
                    original=0x5f5e+side*200
                    for reg,value in ((UC_ARM_REG_R0,original),(UC_ARM_REG_R1,0),
                                      (UC_ARM_REG_R4,slot),(UC_ARM_REG_R5,side),(UC_ARM_REG_R6,cls)):
                        uc.reg_write(reg,value)
                    uc.reg_write(UC_ARM_REG_CPSR,uc.reg_read(UC_ARM_REG_CPSR)&~(1<<30))
                    uc.reg_write(UC_ARM_REG_SP,stack)
                    uc.emu_start(slide+0x286c08,slide+0x286c0c,count=150)
                    expected=0x54000+2*(slot-200)+side if cls==11 and slot in high_slots else original+slot
                    require(uc.reg_read(UC_ARM_REG_R0)==expected,'Original or extended hand ID changed')
        checks.append(f'{slide:x}: extended paired files and all 14 original class lookups')
        # Simulate a future GS recipe for a numerically overlapping family.
        # Type 7 keeps the row; type 12 must never inherit the acquisition path.

        for getter,field in ((0x6f9658,6),(0x70153c,4)):
            gsrow=call(slide+getter,[shop,7,0])
            for family in {v[0] for v in bindings.values()}:
                uc.mem_write(gsrow+field,struct.pack('<H',family))
                require(call(slide+getter,[shop,12,0])==0,'GS recipe leaked into Frontier Magnet Spike')
                require(call(slide+getter,[shop,7,0])==gsrow,'GS recipe changed')
            uc.mem_write(gsrow+field,struct.pack('<H',1))
            require(call(slide+getter,[shop,12,0])==gsrow,'Legacy MS recipe lost')
        checks.append(f'{slide:x}: all {len(roster)} Frontier Magnet Spike records; recipe locks and GS isolation')
        for address in (0x13c208,0x13eef8):
            result=call(slide+address,[manager,25,1]);require(tfbase<=result<tfbase+tf.size,'Tonfa row not returned')
            row=bytes(uc.mem_read(result,40));vt=u32(row,0)
            require(tfbase<=vt<tfbase+tf.size,'Vtable not private')
            require(call(u32(uc.mem_read(vt+0x18,4),0),[result])==25,'Wrong equipment identity')
            require(call(u32(uc.mem_read(vt+0xe4,4),0),[result])==1,'Wrong level offset')
            ptr=call(u32(uc.mem_read(vt+0x3c,4),0),[result]);require(bytes(uc.mem_read(ptr,16))==b'Petrified Tonfa\0','Wrong name')
            require(row[13:16]==bytes([7,0,0]) and not any(row[28:38]),'Wrong capped family')
            checks.append(f'{slide:x}/{address:x}: private Tonfa row, native donor, vtable/name/offset')
            for key,(equip_id,model) in FORGES.items():
                result=call(slide+address,[manager,25,equip_id])
                require(int.from_bytes(uc.mem_read(result+8,2),'little')==model,'Wrong model slot')
                ptr=call(u32(uc.mem_read(vt+0x3c,4),0),[result])
                expected=('Gold Tonfa Odes' if key=='383C' else recipes[key]['name']).encode('utf8')+bytes(1)
                require(bytes(uc.mem_read(ptr,len(expected)))==expected,'Wrong variant name')
                require(call(u32(uc.mem_read(vt+0xe4,4),0),[result])==starts[equip_id],'Wrong catalog level offset')
            for ident in (0,157,65535,0xffffffff):require(call(slide+address,[manager,25,ident])==0,'Invalid ID accepted')
            require(call(slide+address,[manager,18,1])==brows+40,'Original DB changed')
        for index in range(1,8):
            result=call(slide+0x13ed08,[manager,25,index]);require(tfbase<=result<tfbase+tf.size,'Missing level')
            row=bytes(uc.mem_read(result,24));require(struct.unpack_from('<H',row,12)[0]==[60,80,90,100,110,140,170][index-1],'Wrong attack')
            require(call(slide+0x13ed08,[manager,18,index])==lrows+24*index,'DB level changed')
            checks.append(f'{slide:x}: Tonfa and original DB level {index}')
        for key,(ident,model) in FORGES.items():
            for lv in range(1,2+len(next_ids[key])):
                index=starts[ident]+lv-1
                result=call(slide+0x13ed08,[manager,25,index])
                require(tfbase<=result<tfbase+tf.size and uc.mem_read(result+8,2)==bytes([ident,lv]),'Wrong catalog level')
                if lv==2:
                    base=call(slide+0x13c208,[manager,25,ident])
                    ptr=call(u32(uc.mem_read(vt+0xbc,4),0),[base,1])
                    child=next_ids[key][0]
                    expected=('Gran Odes' if child=='383D' else recipes[child]['name']).encode()+bytes(1)
                    require(bytes(uc.mem_read(ptr,len(expected)))==expected,'Wrong upgrade display name')
        for index in (0,end,65535,0xffffffff):require(call(slide+0x13ed08,[manager,25,index])==0,'Invalid level accepted')
        wrapped=0x20006000
        uc.mem_write(wrapped,struct.pack('<IHH',0,25,1))
        result=call(slide+0x13f060,[manager,wrapped]);require(tfbase<=result<tfbase+tf.size,'Equipment-record getter failed')
        uc.mem_write(wrapped,struct.pack('<IHH',0,18,1))
        require(call(slide+0x13f060,[manager,wrapped])==brows+40,'Native equipment-record getter changed')
        checks.append(f'{slide:x}: record convenience getter, Tonfa and native DB')
        # Original mapper is an unchecked table load. Verify every existing
        # type against its original table value, then test the added type.
        literal=u32(patched,0xdaeb4);table=(0xdaea8+8+literal)&0xffffffff
        for typ in range(25):
            require(call(slide+0xdaea4,[typ])==u32(patched,table+4*typ),'Existing class mapping changed')
        slot_table=(0xdae74+u32(patched,0xdae78))&0xffffffff
        for typ in range(25):
            require(call(slide+0xdae68,[typ])==u32(patched,slot_table+4*typ),'Existing equipment slot changed')
        require(call(slide+0xdae68,[25])==0,'Tonfa did not select the hunter weapon slot')
        require(call(slide+0xdaea4,[25])==11,'Tonfa actor mapper failed')
        require(call(slide+0xdae68,[26])==0,'Greatbow worn slot differs')
        require(call(slide+0xdaea4,[26])==10,'Greatbow actor mapper failed')
        checks.append(f'{slide:x}: 25 native class mappings retained; Tonfa selects actor 11')
        # On Windows the modules load 0x440000 above their guest layout.
        # Exercise the continuation with an independently relocated main pointer.
        base_cell = tfbase + r['symbols']['ff_main_base']
        relocated_main = slide - 0x440000
        uc.mem_write(base_cell, struct.pack('<I', relocated_main))
        uc.reg_write(UC_ARM_REG_R0, 18)
        uc.reg_write(UC_ARM_REG_SP, stack)
        resume = relocated_main + 0xdaea8
        uc.mem_map(resume & ~4095, 4096)
        uc.emu_start(tfbase + r['symbols']['ff_class_tramp'], resume, count=100)
        require(uc.reg_read(UC_ARM_REG_PC) == resume and uc.reg_read(UC_ARM_REG_SP) == stack,
                'Mapper ignored independently relocated main')
        uc.mem_write(base_cell, struct.pack('<I', slide))
        checks.append(f'{slide:x}: mapper resumes in independently relocated main')
        # Compare both classifiers to their actual pre-Tonfa entry paths.
        # A fresh instruction-cache translation is required after code writes.
        slot = 0x20008000
        owner = 0x20009000
        def classify(typ):
            packed = struct.pack('<H', 0xa5e0 | typ)
            uc.mem_write(slot + 0x20, packed)
            slot_kind = call(slide + 0x145b58, [slot, 0])
            uc.mem_write(slot + 4, packed)
            uc.reg_write(UC_ARM_REG_R0, owner)
            uc.reg_write(UC_ARM_REG_R1, slot)
            uc.reg_write(UC_ARM_REG_R2, 0)
            uc.reg_write(UC_ARM_REG_SP, stack)
            uc.emu_start(slide + 0x26ee54, slide + 0x26ee80, count=100)
            require(uc.reg_read(UC_ARM_REG_PC) == slide + 0x26ee80, 'Missing record bounds check')
            index = uc.reg_read(UC_ARM_REG_R0)
            end = slide + (0x26efd4 if index > 14 else 0x26ee98)
            uc.emu_start(slide + 0x26ee80, end, count=20)
            require(uc.reg_read(UC_ARM_REG_PC) == end, 'Unexpected record classifier path')
            require(bytes(uc.mem_read(slot + 4, 2)) == packed and
                    bytes(uc.mem_read(slot + 0x20, 2)) == packed, 'Equipment identity changed')
            return slot_kind, index, uc.reg_read(UC_ARM_REG_R0)

        sites = (0x26ee78, 0x145b74)
        route_bytes = [bytes(uc.mem_read(slide + at, 4)) for at in sites]
        for at, word in zip(sites, (0xe2400007, 0xe1a00005)):
            uc.mem_write(slide + at, struct.pack('<I', word))
            uc.ctl_remove_cache(slide + at, slide + at + 4)
        native_kinds = [classify(typ) for typ in range(25)]
        for at, code in zip(sites, route_bytes):
            uc.mem_write(slide + at, code)
            uc.ctl_remove_cache(slide + at, slide + at + 4)
        require([classify(typ) for typ in range(25)] == native_kinds, 'Existing classifier changed')
        require(classify(25) == native_kinds[18], 'Tonfa did not take melee donor classification')
        require(classify(26) == native_kinds[17], 'Greatbow classification differs from Bow')
        checks.append(f'{slide:x}: both packed equipment classifiers retain all original results and classify Tonfa')
        # Execute the real inline load switch up to its native continuation.
        info=0x20007000
        for typ in [7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,25,26]:
            uc.mem_write(info+0x4d4,b'\xff')
            uc.reg_write(UC_ARM_REG_R0,typ);uc.reg_write(UC_ARM_REG_R4,0)
            uc.reg_write(UC_ARM_REG_R5,info);uc.reg_write(UC_ARM_REG_SP,stack)
            uc.emu_start(slide+0x3c1830,slide+0x3c1928,count=1000)
            require(uc.reg_read(UC_ARM_REG_PC)==slide+0x3c1928,'Class switch did not resume')
            require(uc.reg_read(UC_ARM_REG_SP)==stack,'Inline route changed stack')
            actual=bytes(uc.mem_read(info+0x4d4,1))[0]
            # Baseline MS routes type 12 elsewhere; this original inline switch
            # skips its store for the old unused slot. Preserve that behavior.
            expected=10 if typ==26 else 11 if typ==25 else 255 if typ==12 else typ-7
            require(actual==expected,f'Wrong actor class stored for type {typ}: {actual}')
        checks.append(f'{slide:x}: native player-info class switch retains original classes and adds Tonfa')
        require(bytes(uc.mem_read(brows+40,40))==db,'Native donor mutated')
        require(bytes(uc.mem_read(lrows,len(lev)))==lev,'Native levels mutated')
        uc.mem_write(bres+0x64,struct.pack('<I',1))
        require(call(slide+0x13c208,[manager,25,1])==0,'Missing donor did not refuse')
        uc.mem_write(bres+0x64,struct.pack('<I',2))
        require(call(slide+0x13c208,[manager,25,1])!=0,'Donor reload did not recover')
        for offset,value in ((0x78,bres),(0xb0,lres)):
            uc.mem_write(manager+offset,bytes(4))
            require(call(slide+0x13c208,[manager,25,1])==0,'Unloaded resource did not refuse')
            uc.mem_write(manager+offset,struct.pack('<I',value))
        require(call(slide+0x13c208,[manager,25,1])!=0,'Reload after null resource did not recover')
        for hook, subtract in ((0xdb408, 1), (0xdb7f4, 7)):
            for typ in range(26):
                uc.reg_write(UC_ARM_REG_SP, stack)
                uc.reg_write(UC_ARM_REG_R0, typ)
                uc.emu_start(slide + hook, slide + hook + 4, count=100)
                expected = ((18 if typ == 25 else typ) - subtract) & 0xffffffff
                require(uc.reg_read(UC_ARM_REG_R0) == expected, 'Equipment dispatch changed')
        checks.append(f'{slide:x}: all 25 original equipment types retain visual and raw dispatch')
        # Exercise the real combat getter through its globals and DB level
        # vtable, including its signed halfword load from the level's raw field.
        delta = struct.unpack('<i', uc.mem_read(slide + 0xdb888, 4))[0]
        cell = struct.unpack('<I', uc.mem_read(slide + 0xdb810 + delta, 4))[0]
        uc.mem_write(cell, struct.pack('<I', manager))
        entry = 0x2000c800
        for level, expected in enumerate((60, 80, 90, 100, 110, 140, 170)):
            uc.mem_write(entry + 4, struct.pack('<HH', 25 | level << 5, 1))
            require(call(slide + 0xdb7e0, [entry]) == expected, 'Wrong Tonfa raw attack')
        uc.mem_write(entry + 4, struct.pack('<HH', 18, 1))
        require(call(slide + 0xdb7e0, [entry]) == struct.unpack_from('<H', levels[0], 8)[0],
                'Starter Dual Blades raw attack changed')
        checks.append(f'{slide:x}: native raw attack accessor, Tonfa levels 1-7 and original Dual Blades')
        # Both category gates precede the same native level lookup.
        for level in range(7):
            uc.mem_write(entry+4,struct.pack('<HH',18 | level << 5,1))
            donor_sharpness=call(slide+0xdb900,[entry])
            uc.mem_write(entry+4,struct.pack('<HH',25 | level << 5,1))
            require(call(slide+0xdb900,[entry])==donor_sharpness,
                    f'Sharpness mismatch for Petrified Tonfa level {level+1}')
        require(donor_sharpness!=0,'Sharpness comparison used an empty donor')
        for kind in (22,23,24,26):
            uc.mem_write(entry+4,struct.pack('<HH',kind,1))
            require(call(slide+0xdb900,[entry])==0,'Unexpected sharpness for non-melee type')
        checks.append(f'{slide:x}: native Petrified Tonfa and Dual Blades sharpness accessors match at levels 1-7')
        for i in range(32):uc.reg_write(UC_ARM_REG_D0+i,0x3ff0000000000000+i)
        call(slide+0x13c208,[manager,25,1])
        for i in range(32):require(uc.reg_read(UC_ARM_REG_D0+i)==0x3ff0000000000000+i,'Hook clobbered VFP register')
        checks.append(f'{slide:x}: unloaded-resident refusal/recovery and D0-D31 preservation')
        # Bow uses a 40-byte base and a 36-byte level record in memory. These
        # are the pinned retail Petrified Bow rows after resource decoding.
        bow_base = bytes.fromhex('00000000010000006b006b0000080300520300000600000001000000020202050504060902030100')
        bow_level = bytes.fromhex('000000000100000001014600000000000000030101020701000000010100000000010102')
        for field,resource,rows,donor,vt in (
                (0x74,0x20090000,0x20091000,bow_base,0x173aae4),
                (0xac,0x20092000,0x20093000,bow_level,0x173adec)):
            uc.mem_write(manager+field,struct.pack('<I',resource))
            uc.mem_write(resource+0x64,struct.pack('<III',2,0,rows))
            uc.mem_write(rows+len(donor),struct.pack('<I',slide+vt)+donor[4:])
        for kind,expected_affinity in ((17,0),(26,80+affinity_bonus)):
            uc.mem_write(entry+4,struct.pack('<HH',kind,1))
            require(call(slide+0xdb88c,[entry])==expected_affinity,'Bow affinity lookup differs')
            require(call(slide+0xdb7e0,[entry])==(70 if kind==17 else 50),'Bow raw lookup differs')
            # Exercise the same coating accessor used by the game.
            expected = bytearray(bow_level[23:35])
            if kind == 26:
                expected[5:10] = bytes([1]*5)
            for coating, enabled in enumerate(expected):
                require(call(slide+0xdc9d4,[entry,coating])==enabled,'Bow coating selection differs')
        for fn in (0x13c208,0x13ed08):
            require(call(slide+fn,[manager,26,0])==0,'Invalid Greatbow ID accepted')
            require(call(slide+fn,[manager,26,112 if fn==0x13ed08 else 56])==0,'Unknown Greatbow family exposed')
        families = (
            ('Hornstake',108,0,11,[1429,1431,1424],[1,4,3],15000),
            ('Nightwatch',62,55,24,[713,718,457],[2,2,2],4200),
            ('Nightspike',64,80,25,[1127,1125,1120],[2,3,3],5400),
            ('Frosttusk',78,25,27,[1150,1144,466],[2,4,2],12000),
            ('Cinderedge',91,10,33,[1358 if released else 1359,1355,1349],[1,3,4],18500),
            ('Stormhowl',86,20,36,[1253,1245,1242],[2,2,4],17500),
            ('Dreadhorn',160,-30,40,[1430,1427,1433],[2,4,2],38000),
            ('Silktide',78,20,43,[1330,1324,1335],[3,4,3],16500),
            ('Eclipse',87,65,44,[1459,1446,1456],[2,4,1],21500),
            ('Comet Lance',108,10,45,[1699,1701,1697],[3,4,1],44000),
            ('Black Ruin',149,5,46,[1656,1655,1657],[1,3,4],65000),
            ('Kingspyre',96,25,47,[1209,1206,1214],[2,4,1],20500),
            ('Gilt Razor',100,40,48,[1407,1404,1417],[2,5,2],23500),
            ('Siegefall',136,-10,49,[1650,1649,1651],[2,5,3],48000),
            ('Emberbill',60,10,50,[691,688,460],[1,2,2],2600),
            ('Thornshriek',83,30,51,[735,737,739],[1,3,2],13500),
            ('Blue Streak',63,30,52,[599,596,591],[3,2,4],1800),
            ('Fanglock',65,10,53,[612,609,454],[3,3,2],2800),
            ('Skyneedle',82,45,54,[1534,1530,1528],[2,4,3],26500),
            ('Abyssal Coil',94,10,55,[878,881,875],[3,2,5],19500),
            ('Chitinweave',61,15,56,[550,553,559],[3,3,4],2100),
            ('Razorweave',123,20,57,[552,557,561],[3,3,4],17000),
            ('Bastionwing',166,15,58,[561,539,562],[6,4,2],29000),
            ('Voltwing',145,20,59,[563,552,539],[5,3,2],29000))
        for family,(name,attack_power,aff,model,materials,qty,cost) in enumerate(families,2):
            base=call(slide+0x13c208,[manager,26,family])
            first=3*family-2 if family<=21 else family+42
            level=call(slide+0x13ed08,[manager,26,first])
            require(uc.mem_read(level+8,2)==bytes([family,1]),'Base level owner')
            vt=u32(uc.mem_read(base,4),0)
            name_fn=u32(uc.mem_read(vt+0x3c,4),0)
            name_ptr=call(name_fn,[base])
            require(bytes(uc.mem_read(name_ptr,len(name)+1))==name.encode()+b'\0','Greatbow name')
            uc.mem_write(entry+4,struct.pack('<HH',26,family))
            require(call(slide+0xdb7e0,[entry])==attack_power and call(slide+0xdb88c,[entry])==((aff+affinity_bonus) & 0xffffffff),f'Greatbow stats {name} {call(slide+0xdb88c,[entry])}')
            require(call(slide+0xdc9d4,[entry,7])==(2 if family==3 else 1),'Greatbow sleep coating')
            require(uc.mem_read(base+8,2)==struct.pack('<H',model) and u32(uc.mem_read(base+16,4),0)==cost,'Greatbow model/price')
            require(uc.mem_read(base+21,1)==bytes([{5:5,6:1,7:3,9:2,10:4,12:4,13:1,15:4,16:1,17:1,20:3,21:3,25:3}.get(family,0)]) and
                    uc.mem_read(level+14,2)==struct.pack('<H',{5:16,6:24,7:26,9:22,10:20,12:42,13:32,15:18,16:14,17:18,20:40,21:22,25:38}.get(family,0)),'Greatbow element')
            for getter,expected in ((0xdb984,base+21),(0xdba5c,level+14)):
                require(call(slide+getter,[entry,0])==uc.mem_read(expected,1)[0],f'{name} native element getter')
                require(call(slide+getter,[entry,1])==0,'Unexpected secondary element')
            for coat in range(5):
                expected=(1,0,int(uc.mem_read(base+21,1)[0]!=0),0,1)[coat]
                require(call(slide+0xdc9d4,[entry,coat])==expected,'Greatbow ammo availability')
            for charge in range(4):
                require(call(slide+0xdc95c,[entry,charge])==(15 if family in (11,21) else 1),'Greatbow shot pattern')
            for coating,boost in ((5,(17,)),(6,(7,19)),(8,(16,)),(9,(6,))):
                require(call(slide+0xdc9d4,[entry,coating])==1+(family in boost),'Greatbow specialty coating')
            recipe=call(slide+0x6f9658,[shop,26,family-1])
            if family<=22:
                require(struct.unpack('<7H',uc.mem_read(recipe+4,14))==(1,family,0,*materials,0),'Greatbow recipe materials')
                require(uc.mem_read(recipe+18,8)==bytes([*qty,0,0 if family==22 else 2,0,0,0]),'Greatbow quantities and unlock')
            else:
                require(not recipe or struct.unpack('<H',uc.mem_read(recipe+6,2))[0]!=family,'Upgrade bypass via direct forge')
            targets=[25+family] if family<=21 else {22:[23],23:[24,25],24:[55]}.get(family,[])
            require(uc.mem_read(base+28,10)==bytes([3 if family<=21 else 1]*len(targets)).ljust(5,b'\0')+bytes(targets).ljust(5,b'\0'),'Greatbow tree links')
            process=call(slide+0x70153c,[shop,26,first-1])
            require(uc.mem_read(process+4,4)==struct.pack('<HH',family,1),'Greatbow process identity')
            if family>22:
                require(uc.mem_read(process+8,12)==struct.pack('<4H4B',*materials,0,*qty,0),'Upgrade recipe')
        require(not call(slide+0x70153c,[shop,26,111]),'Invalid upgrade')
        direct=(
            (66, 0, [320, 319, 318], [3, 4, 6]),
            (131, 0, [1430, 1425, 1431], [1, 3, 5]),
            (80, 0, [714, 711, 458], [3, 2, 2]),
            (83, 0, [1128, 1121, 1133], [2, 4, 1]),
            (101, 24, [1151, 1145, 467], [2, 4, 2]),
            (118, 32, [1359, 1356, 1362], [2, 4, 2]) if released else
            (118, 32, [1358, 1356, 1362], [1, 4, 2]),
            (112, 36, [1254, 1246, 1243], [3, 2, 4]),
            (179, 0, [1430, 1434, 1425], [3, 2, 6]),
            (97, 31, [1331, 1325, 1336], [3, 4, 3]),
            (105, 28, [1460, 1447, 1457], [2, 3, 1]),
            (126, 0, [1703, 1699, 1705], [1, 4, 4]),
            (166, 48, [1656, 1654, 1655], [2, 5, 3]),
            (122, 40, [1210, 1207, 1215], [3, 4, 1]),
            (121, 0, [1408, 1413, 1405], [3, 2, 5]),
            (150, 24, [1652, 1651, 1649], [1, 4, 6]),
            (81, 21, [689, 686, 461], [2, 4, 2]),
            (105, 26, [736, 738, 740], [1, 3, 2]),
            (85, 0, [600, 597, 592], [4, 3, 5]),
            (87, 0, [613, 610, 455], [4, 3, 2]),
            (101, 48, [1535, 1531, 1533], [2, 3, 2]),
            (115, 32, [879, 882, 876], [3, 2, 5]),
        )
        for family,(lv_raw,power,mats,qty) in enumerate(direct,1):
            base=call(slide+0x13c208,[manager,26,family])
            require(uc.mem_read(base+13,1)[0]==3,'Missing Lv3')
            level=call(slide+0x13ed08,[manager,26,3*family-1])
            require(uc.mem_read(level+8,2)==bytes([family,2]),'Lv2 ownership')
            uc.mem_write(entry+4,struct.pack('<HH',26|32,family))
            require(call(slide+0xdb7e0,[entry])==lv_raw and call(slide+0xdba5c,[entry,0])==power,f'Lv2 stats {family}')
            prev=call(slide+0x13ed08,[manager,26,3*family-2])
            require(uc.mem_read(prev+13,1)==uc.mem_read(level+13,1) and uc.mem_read(prev+19,16)==uc.mem_read(level+19,16),'Lv2 lost affinity, shot or coating')
            process=call(slide+0x70153c,[shop,26,3*family-2])
            require(uc.mem_read(process+4,16)==struct.pack('<6H4B',family,2,*mats,0,*qty,0),'Lv2 cost')
        # GU enumerates a dense list of recipes, independent of the saved ID.
        forge_ids=[1]
        for index in range(1,29):
            recipe=call(slide+0x6f9658,[shop,26,index])
            forge_ids.append(struct.unpack('<H',uc.mem_read(recipe+6,2))[0])
        require(forge_ids==list(range(1,23))+list(range(47,54)), 'Non-contiguous Greatbow forge list')
        require(not call(slide+0x6f9658,[shop,26,29]), 'Phantom forge row')
        lines=(
            ('Queenspine', 100, 6800, 15, 1, 5, [[74, 15, [1180, 1175, 1178], [2, 4, 3]], [97, 24, [1181, 1176, 1173], [3, 4, 6]], [155, 34, [1182, 1179, 1184], [2, 4, 1]]]),
            ('Slagknuckle', 101, 11800, 0, 0, 9, [[96, 0, [1084, 1073, 1080], [2, 3, 4]], [118, 0, [1085, 1074, 1081], [2, 4, 4]], [170, 0, [1086, 1075, 1090], [2, 4, 1]]]),
            ('Shearwake', 102, 7100, 35, 0, 0, [[85, 0, [998, 995, 992], [2, 4, 4]], [108, 0, [999, 996, 993], [3, 4, 5]], [148, 0, [1000, 997, 994], [3, 5, 6]]]),
            ('Breakwater', 103, 5900, 0, 2, 8, [[81, 16, [980, 977, 969], [2, 4, 1]], [105, 26, [981, 978, 969], [3, 5, 3]], [162, 37, [982, 979, 970], [2, 5, 2]]]),
            ('Catnap', 164, 3200, 15, 0, 7, [[58, 0, [1783, 312, 276], [1, 2, 6]], [79, 0, [1783, 458, 528], [3, 2, 4]], [141, 0, [1784, 459, 529], [2, 3, 3]]]),
            ('Cutpurse', 165, 3900, 40, 0, 6, [[61, 0, [1783, 278, 294], [2, 5, 4]], [84, 0, [1783, 455, 313], [3, 2, 3]], [147, 0, [1784, 85, 456], [2, 2, 3]]]),
            ('Vespersting', 166, 7800, 20, 2, 6, [[86, 14, [544, 1015, 542], [3, 3, 4]], [106, 21, [546, 1019, 541], [3, 2, 4]], [135, 30, [547, 1020, 543], [3, 2, 5]]]),
        )
        for owner,(title,model,price,aff,el,boost,ranks) in enumerate(lines,47):
            base=call(slide+0x13c208,[manager,26,owner])
            vt=u32(uc.mem_read(base,4),0)
            ptr=call(u32(uc.mem_read(vt+0x3c,4),0),[base])
            require(uc.mem_read(ptr,len(title)+1)==title.encode()+bytes(1),'New Greatbow name')
            require(uc.mem_read(base+8,2)==struct.pack('<H',model) and u32(uc.mem_read(base+16,4),0)==price,'New Greatbow model/price')
            require(uc.mem_read(base+13,2)==bytes([3,0]) and uc.mem_read(base+28,10)==(bytes([3,0,0,0,0,54,0,0,0,0]) if owner==53 else bytes(10)),'Unexpected branches')
            for lv,(atk,power,mats,qty) in enumerate(ranks,1):
                idx=88+3*(owner-47)+lv
                row=call(slide+0x13ed08,[manager,26,idx])
                require(uc.mem_read(row+8,2)==bytes([owner,lv]),'New family level identity')
                uc.mem_write(entry+4,struct.pack('<HH',26|((lv-1)<<5),owner))
                require(call(slide+0xdb7e0,[entry])==atk and call(slide+0xdb88c,[entry])==aff+affinity_bonus,'New Greatbow attack/affinity')
                require(call(slide+0xdb984,[entry,0])==el and call(slide+0xdba5c,[entry,0])==power,'New Greatbow element')
                require(uc.mem_read(row+12,1)==bytes([lv*10 if owner==50 else 0]),'Shell defense')
                for slot in range(5,10):
                    require(call(slide+0xdc9d4,[entry,slot])==1+(slot==boost),'New Greatbow coating')
                require(call(slide+0xdc95c,[entry,3])==(15 if owner==49 else 1),'New Greatbow shot')
                if lv==1:
                    recipe=call(slide+0x6f9658,[shop,26,owner-25])
                    require(uc.mem_read(recipe+4,18)==struct.pack('<7H4B',1,owner,0,*mats,0,*qty,0),'New forge cost')
                    require(uc.mem_read(recipe+22,4)==bytes([2,0,0,0]),'Unlock material')
                else:
                    recipe=call(slide+0x70153c,[shop,26,idx-1])
                    require(uc.mem_read(recipe+4,16)==struct.pack('<6H4B',owner,lv,*mats,0,*qty,0),'New upgrade cost')
        for owner,name,model,cost,atk,aff,el,power,slot,mats,qty in (
                (54,'Gilded Sting',167,58000,160,25,2,38,6,[1709,1707,1712],[2,4,3]),
                (55,"Queen's Aegis",168,42000,177,15,0,0,8,[1026,1022,1030],[3,5,1])):
            level=owner+56
            base=call(slide+0x13c208,[manager,26,owner])
            row=call(slide+0x13ed08,[manager,26,level])
            vt=u32(uc.mem_read(base,4),0)
            ptr=call(u32(uc.mem_read(vt+0x3c,4),0),[base])
            require(uc.mem_read(ptr,len(name)+1)==name.encode()+bytes(1),'Insect final name')
            require(uc.mem_read(base+8,2)==struct.pack('<H',model) and u32(uc.mem_read(base+16,4),0)==cost,'Insect model or price')
            require(uc.mem_read(base+38,2)==struct.pack('<H',level) and uc.mem_read(row+8,2)==bytes([owner,1]),'Insect final level')
            require(owner not in forge_ids and uc.mem_read(base+13,2)==bytes([1,0]) and not any(uc.mem_read(base+28,10)),'Insect final gate')
            uc.mem_write(entry+4,struct.pack('<HH',26,owner))
            for getter,args,want in ((0xdb7e0,[],atk),(0xdb88c,[],aff+affinity_bonus),(0xdb984,[0],el),(0xdba5c,[0],power),(0xdc95c,[3],1)):
                require(call(slide+getter,[entry,*args])==want,'Insect final stat')
            for coat in range(5,10):
                require(call(slide+0xdc9d4,[entry,coat])==1+(coat==slot),'Insect specialty')
            recipe=call(slide+0x70153c,[shop,26,level-1])
            require(uc.mem_read(recipe+4,16)==struct.pack('<6H4B',owner,1,*mats,0,*qty,0),'Insect final cost')
        evolutions=(
            ('Adamant Spine', 60, 84, 0, 140, 0, 18000, [329, 325, 332], [3, 4, 2], [333, 428, 331], [1, 2, 3]),
            ('Faultbreaker', 61, 150, 0, 174, 0, 35500, [1427, 1430, 1433], [3, 4, 2], [441, 1435, 1430], [1, 2, 3]),
            ('Dreamwarden', 62, 115, 0, 140, 0, 21500, [712, 715, 459], [3, 4, 2], [439, 723, 719], [1, 2, 3]),
            ('Moonless Fang', 63, 106, 0, 145, 0, 26500, [1129, 1126, 1122], [3, 4, 2], [1135, 1137, 1129], [1, 2, 3]),
            ('Glacial Tusk', 64, 126, 30, 151, 38, 32000, [1147, 1149, 1151], [3, 4, 2], [441, 1155, 1151], [1, 2, 3]),
            ('Caldera Edge', 65, 147, 38, 170, 46, 38500, [1356, 1353, 1359], [3, 4, 2], [1365, 1367, 1362], [1, 2, 3]),
            ('Tempest Howl', 66, 139, 43, 161, 52, 38000, [1249, 1254, 1246], [3, 4, 2], [1257, 1254, 1251], [1, 2, 3]),
            ('Worldsplitter', 67, 196, 0, 214, 0, 55000, [1435, 1427, 1430], [3, 4, 2], [441, 1434, 1430], [1, 2, 3]),
            ('Pearlcurrent', 68, 121, 38, 141, 46, 36500, [1328, 1325, 1331], [3, 4, 2], [1339, 1331, 1336], [1, 2, 3]),
            ('Umbral Eclipse', 69, 130, 34, 151, 42, 42000, [1447, 1460, 1453], [3, 4, 2], [1457, 1460, 1447], [1, 2, 3]),
            ('Starfall Lance', 70, 143, 0, 161, 0, 58000, [1699, 1701, 1697], [3, 4, 2], [1703, 1699, 1705], [1, 2, 3]),
            ('Last Cataclysm', 71, 184, 54, 202, 62, 65500, [1657, 1655, 1656], [3, 4, 1], [1662, 1656, 1657], [1, 1, 3]),
            ('Crownfire', 92, 145, 46, 168, 54, 40000, [1210, 1207, 1212], [3, 4, 2], [1215, 1210, 1214], [1, 1, 1]),
            ('Gilded Tempest', 94, 142, 0, 163, 0, 42000, [1408, 1411, 1416], [3, 4, 2], [1421, 1408, 1413], [1, 2, 3]),
            ("Citadel's End", 95, 166, 30, 183, 37, 60000, [1651, 1649, 1650], [3, 4, 1], [1652, 1650, 1649], [1, 2, 3]),
            ('Sunburst Beak', 96, 117, 28, 149, 36, 24500, [687, 694, 462], [3, 4, 2], [690, 696, 692], [1, 2, 3]),
            ('Venom Anthem', 97, 130, 32, 152, 40, 35000, [738, 732, 740], [3, 4, 2], [439, 742, 736], [1, 2, 3]),
            ('Cobalt Rush', 98, 119, 0, 148, 0, 22000, [598, 593, 601], [3, 4, 2], [439, 602, 601], [1, 1, 3]),
            ('Nervebinder', 99, 121, 0, 152, 0, 23500, [611, 606, 614], [3, 4, 2], [439, 615, 456], [1, 1, 3]),
            ('Heavenpiercer', 87, 121, 54, 146, 62, 47500, [1529, 1531, 1535], [3, 4, 2], [1553, 1535, 1533], [1, 2, 3]),
            ('Maelstrom Coil', 89, 137, 39, 157, 47, 39000, [879, 882, 884], [3, 4, 2], [890, 892, 879], [1, 2, 3]),
        )
        for family,(name,model,r3,p3,rf,pf,value,m3,q3,mf,qf) in enumerate(evolutions,1):
            source=call(slide+0x13c208,[manager,26,family])
            target=call(slide+0x13c208,[manager,26,family+25])
            require(uc.mem_read(source+28,10)==bytes([3,0,0,0,0,25+family,0,0,0,0]),'Wrong branching level')
            require(not any(uc.mem_read(target+28,10)) and uc.mem_read(target+13,2)==bytes([1,0]),'Nonterminal evolution')
            require(family+25 not in forge_ids,'Direct forge bypass')
            require(u32(uc.mem_read(target+16,4),0)==value and uc.mem_read(target+8,2)==struct.pack('<H',model),'Evolution model or price')
            vt=u32(uc.mem_read(target,4),0)
            ptr=call(u32(uc.mem_read(vt+0x3c,4),0),[target])
            require(uc.mem_read(ptr,len(name)+1)==name.encode()+bytes(1),'Evolution name')
            orig=call(slide+0x13ed08,[manager,26,3*family-2])
            for owner,lv,idx,atk,pwr,mats,qty in ((family,3,3*family,r3,p3,m3,q3),(family+25,1,67+family,rf,pf,mf,qf)):
                row=call(slide+0x13ed08,[manager,26,idx])
                require(uc.mem_read(row+8,2)==bytes([owner,lv]),'Upgrade ownership')
                require(uc.mem_read(orig+13,1)==uc.mem_read(row+13,1) and uc.mem_read(orig+19,16)==uc.mem_read(row+19,16),'Lost affinity, shots or coatings')
                uc.mem_write(entry+4,struct.pack('<HH',26|((lv-1)<<5),owner))
                require(call(slide+0xdb7e0,[entry])==atk and call(slide+0xdba5c,[entry,0])==pwr and call(slide+0xdb984,[entry,0])==uc.mem_read(source+21,1)[0],f'Upgrade stats {name}')
                process=call(slide+0x70153c,[shop,26,idx-1])
                require(uc.mem_read(process+4,16)==struct.pack('<6H4B',owner,lv,*mats,0,*qty,0),'Upgrade costs')
        checks.append(f'{slide:x}: 21 Lv2, Lv3 and named Greatbow evolutions, tree gates, costs, models and stats')
        checks.append(f'{slide:x}: 29 Greatbow forges and 26 upgrade-only forms, coatings and elements')
        # Exercise the compiled Greatbow release, projectile, and contact paths.
        # Substitute only engine callbacks (action dispatch and Valor flag query).
        hunter, info, shell, shot, attack = (0x20050000,0x20056000,0x20058000,0x2005a000,0x2005b000)
        actors, actor_vt, flag_stub = 0x2005c000,0x2005d000,0x2005e000
        def word(addr,value): uc.mem_write(addr,struct.pack('<I',value))
        def half(addr,value): uc.mem_write(addr,struct.pack('<H',value))
        def combat(name,*args): return call(tfbase+r['symbols']['ff_greatbow_'+name],list(args))
        word(slide+0x1885b58,actors); word(actors+28,hunter)
        word(hunter+0x2b78,74)
        word(hunter+0x13c4,info); word(hunter,actor_vt); word(actor_vt+0x1b0,flag_stub)
        # GU has 191 allocated list words, with IDs 1..190 in the stock list.
        # Run the real menu continuation with a full list and guard the next word.
        panel, ids = 0x20064000, 0x20064100
        word(panel,ids)
        for kind in (17,26):
            half(info+28,kind); half(info+30,27)
            word(panel+4,191)
            word(ids+190*4,0)
            word(ids+191*4,0xabc123)
            uc.reg_write(UC_ARM_REG_R4,panel)
            uc.reg_write(UC_ARM_REG_R5,actors)
            uc.reg_write(UC_ARM_REG_R6,191)
            uc.reg_write(UC_ARM_REG_R7,190)
            uc.reg_write(UC_ARM_REG_R8,10)
            uc.reg_write(UC_ARM_REG_R9,actors)
            uc.reg_write(UC_ARM_REG_SP,stack)
            uc.emu_start(slide+0x54ac04,slide+0x54ac88,count=200)
            require(uc.reg_read(UC_ARM_REG_PC)==slide+0x54ac88,'Hunter Art list loop')
            require(uc.reg_read(UC_ARM_REG_R7)==190+(kind==26),'Ironroot list count')
            require(u32(uc.mem_read(ids+190*4,4),0)==(191 if kind==26 else 0),'Ironroot listing')
            require(u32(uc.mem_read(ids+191*4,4),0)==0xabc123,'Hunter Art list overflow')
            for art in range(71,80):
                require(call(slide+0x277848,[actors,10,art])==(kind==26),'Art equipment gate')
                require(call(slide+0x524040,[actors,art])==(kind==26),'Art unlock gate')
                require(not call(slide+0x277848,[actors,5,art]),'unused class claimed Greatbow Art')
            require(call(slide+0x277848,[actors,10,191])==(kind==26),'Ironroot equipment gate')
            require(call(slide+0x524040,[actors,191])==(kind==26),'Ironroot unlock gate')
            require(call(slide+0x277848,[actors,10,8])==1,'Castle Walls unavailable')
        # All three item-box and quest slots share this rank gate. Test
        # the full save ID range, including the alternate insect branches.
        ranks=0
        for bow in range(1,56):
            multi=bow<=21 or 47<=bow<=53
            for lv in range(3 if multi else 1):
                half(info+28,26+(lv<<5)); half(info+30,bow)
                limit=lv if multi else {22:0,23:1}.get(bow,2)
                for art in range(71,80):
                    want=(art-71)%3<=limit
                    require(call(slide+0x277848,[actors,10,art])==want,'Art rank eligibility')
                    require(call(slide+0x524040,[actors,art])==want,'Art rank unlock')
                require(call(slide+0x524040,[actors,191])==1,'Ironroot rank regression')
                ranks+=1
        require(ranks==111,'Art equipment coverage')
        for bow,lv in [(0,0),(56,0),(23,1),(1,3)]:
            half(info+28,26+(lv<<5)); half(info+30,bow)
            require(not call(slide+0x524040,[actors,71]),'malformed Greatbow Art unlock')
        half(info+28,26); half(info+30,1)
        checks.append(f'{slide:x}: 111 Greatbow levels, menu and quest Art progression')
        checks.append(f'{slide:x}: Greatbow-only Ironroot, native Castle Walls, list capacity')
        word(flag_stub,0xe3a00001); word(flag_stub+4,0xe12fff1e) # active Valor
        word(slide+0x281998,0xe12fff1e) # motion playback is an engine callback
        # Record SetAction(group, action) in two unused words of the fixture.
        for i,insn in enumerate((0xe58010a0,0xe58020a4,0xe12fff1e)):
            word(slide+0x2831e0+4*i,insn)
        half(info+28,26); half(info+30,1); half(hunter+0x4b4,0x5fe)
        sound_mgr, bank = 0x20065000, 0x20066000
        word(slide+0x1896f5c,sound_mgr); word(hunter+0x129c,bank)
        word(slide+0x4df890,0xe3a00001); word(slide+0x4df894,0xe12fff1e)
        word(slide+0x887648,0xe12fff1e) # fixture bank needs no refcount
        word(shell,slide+0x1761870); word(shell+0x136c,shot); word(shot+12,hunter)
        word(attack+12,shell); word(attack+0x70,hunter)
        uc.mem_write(attack+0x10,b'\x01'); uc.mem_write(attack+0x6d,b'\x01')
        cases = (
                (14,3,4,False,False,220),(14,3,8,False,False,165),(14,1,0,True,False,165),
                (15,0,24,False,False,225),(15,0,22,False,False,165),
                (17,4,16,False,False,165),(18,0,0,True,False,165),
                (20,1,0,True,False,165),(21,1,0,True,False,55),
                (8,1,0,True,False,264),(9,1,0,True,False,139),(11,1,0,True,False,58),(12,1,0,True,False,244),(1,0,24,False,False,190),(1,1,0,True,False,165),(1,2,0,True,False,165),(1,2,0,True,True,200),
                (1,0,4,False,False,175),(1,3,4,False,False,195),(1,3,10,False,False,165),(4,3,10,False,False,195),
                (4,3,12,False,False,165),(4,3,10,True,False,165),
                (1,4,16,False,False,165),(1,5,0,False,False,190))
        # Repeat the timing and perk checks with the named final forms equipped.
        extra_cases=((47,1,0,True,False,165),(48,0,24,False,False,210),
                     (48,0,22,False,False,165),(49,1,0,True,False,55),
                     (50,1,0,True,False,165),(51,1,0,True,False,165),
                     (52,0,0,True,False,165),(53,0,0,True,False,165),
                     (54,0,0,True,False,165),(55,0,0,True,False,165))
        # Isolate weapon scaling from hit zones, critical rolls and missed shots.
        # All styles and ranks consume effective attack exactly once.
        normal=tuple((i,0,0,True,False,165) for i in range(1,22))
        timed=((14,0,4,False,False,190),(15,0,24,False,False,225),
               (4,3,10,False,False,195))
        fixtures=cases*2+extra_cases
        matched=[]
        for n,(family,style,hold,queued,rebound,motion) in enumerate(fixtures+normal+timed):
            at_listed_attack=n>=len(fixtures)
            evolved=len(cases)<=n<2*len(cases) or at_listed_attack
            test_raw={8:160,9:84,11:106,12:148}.get(family,100)
            if style == 0 and profile in ("power", "draw108", "strafe90", "armor90", "emergency90", "final90", "polish95"):
                motion = {165: 190, 175: 195}.get(motion, motion+10)
            elif style == 0 and profile == "force":
                if motion == 165: motion = 207
                elif motion == 175: motion = 228
                elif hold >= 24: motion += 29
                elif family == 14 and hold < 7: motion += 53
            elif style == 0 and profile in ("damage","precision","handling","pivot","recovery25","guard185","steadfast"):
                if motion == 165: motion = standard_mv
                elif motion == 175: motion = 185 if profile in ("precision","handling","pivot","recovery25","guard185","steadfast") else 195
            if at_listed_attack:
                test_raw=evolutions[family-1][4]
                motion=shot_power(test_raw,motion)
                if family in (11,21): motion=(motion+1)//3
            elif final90:
                # Legacy fixture values for these four families already include
                # their non-100 attack or Pierce distribution. Rebuild from MV.
                mv = 165 if family in (8,9,11,12,21,49) else motion
                motion = shot_power(test_raw,mv)
                if family in (11,21,49): motion=(motion+1)//3
            half(info+30,family+25 if evolved else family)
            half(info+0x320,test_raw)
            uc.mem_write(sound_mgr+0xec,bytes(64*0x24))
            uc.mem_write(info+0x4d9,bytes([style]))
            if rebound:
                half(hunter+0x13d6,75)
                combat('action',hunter,1,236)
                require(combat('action',hunter,128,0)==0,'vault blocked a pin')
                combat('action',hunter,1,236)
                require(combat('action',hunter,64,4)==0xffffffff,'vault knockback')
                half(hunter+0x2506,1); half(hunter+0x250a,236)
                combat('tick',hunter)
                # Stub the gameplay camera's stick-yaw lookup. The replant must
                # retain the selected heading when the stick returns to neutral.
                word(slide+0x27f5d0,0xe59000a8)  # ldr r0,[r0,#0xa8]
                word(hunter+0xa8,0x8000)
                word(slide+0x27f5d4,0xe12fff1e)
                for trig in (0x13efde8,0x13efdf4):
                    word(slide+trig,0xe12fff1e)
                half(hunter+0x250a,266); half(hunter+0x1410,127)
                combat('tick',hunter)
                require(u32(uc.mem_read(hunter+0x14a0,4),0)==0x8000,'landing stick ignored')
                require(combat('action',hunter,64,3)==0xffffffff,'landing knockback')
                # A fresh vault must not inherit the previous landing input.
                combat('action',hunter,1,236)
                half(hunter+0x1410,0)
                word(hunter+0x14a0,0x1234)
                combat('tick',hunter)
                require(u32(uc.mem_read(hunter+0x14a0,4),0)==0x1234,'stale landing turn')
                half(hunter+0x1410,127)
                combat('tick',hunter)
                # A late correction during the step wins, even if GU resets
                # the actor's heading before a neutral-stick replant.
                half(hunter+0x2506,2); half(hunter+0x250a,0)
                word(hunter+0xa8,0x4000)
                combat('tick',hunter)
                require(u32(uc.mem_read(hunter+0x14a0,4),0)==0x4000,'late turn ignored')
                half(hunter+0x1410,0)
                word(hunter+0x14a0,0)
            require(combat('action',hunter,16,2)==2,'style plant refused')
            if rebound:
                require(u32(uc.mem_read(hunter+0x14a0,4),0)==0x4000,'lost landing turn')
            half(hunter+0x2506,16); half(hunter+0x250a,2)
            require(combat('root_locked',hunter)==1,'unlocked planted hunter')
            if style==0:
                half(hunter+0x13d6,75)
                # Sampling the Art timer must not advance the simulated draw.
                word(hunter+0x1c,0)
                half(info+0x242,191)
                word(hunter+0x27d0,0x45610000)  # 3600 native frames
                combat('tick',hunter)
                require(uc.mem_read(hunter+0x27d0,4)==struct.pack('<f',900),'Ironroot duration')
                for reaction in (4,17):
                    require(combat('action',hunter,64,reaction)==0xffffffff,'Ironroot interruption')
                require(combat('action',hunter,128,0)==0,'Ironroot blocked pin')
                half(info+0x242,8)
                require(combat('action',hunter,64,17)==17,'Castle Walls gained Ironroot protection')
                word(hunter+0x27d0,0)
                half(info+0x242,0)
            require(combat('action',hunter,1,166)==0xffffffff,'pre-release evade escaped lock')
            if queued: require(combat('action',hunter,16,0)==0xffffffff,'early projectile')
            uc.mem_write(hunter+0x1c,struct.pack('<f',4))
            charge = 64 if style==2 and rebound else (charge_ticks-24 if family in (9,51) else charge_ticks)
            word(hunter+0xa0,0)
            if rebound:
                require(combat('action',hunter,64,2)==0xffffffff,'replant flinch')
                require(combat('action',hunter,64,17)==0xffffffff,'replant wind pressure')
                half(hunter+0x1410,127)
                word(hunter+0xa8,0x8000)  # different heading requested after plant
            for _ in range(charge//2-1): combat('tick',hunter)
            require(u32(uc.mem_read(hunter+0xa0,4),0)==0,'released before full draw')
            combat('tick',hunter)
            if queued: require(u32(uc.mem_read(hunter+0xa0,4),0)==16,'late buffered release')
            for _ in range(hold//2): combat('tick',hunter)
            if rebound:
                require(combat('action',hunter,64,2)==2,'armor persisted into draw')
                require(combat('action',hunter,64,17)==17,'wind protection persisted into draw')
                require(u32(uc.mem_read(hunter+0x14a0,4),0)==0x4000,'planted heading changed')
                half(hunter+0x1410,0)
            sound=uc.mem_read(sound_mgr+0xec,0x24*8)
            expected_cues=[58,61]+([] if queued else [62]+([63] if hold>=24 else []))
            posted=[u32(sound,n+0x10) for n in range(0,len(sound),0x24) if sound[n]]
            require(posted==expected_cues and all(u32(sound,0x24*n+0x20)==bank
                    for n in range(len(posted))),f'Greatbow cue sequence {posted} vs {expected_cues}')
            require(combat('action',hunter,16,0)==0,'charged shot refused')
            uc.mem_write(shell+0x1010,struct.pack('<3f',2,-1,6))
            half(hunter+0x250a,0); combat('arrow',shell)
            speed = (2 if family == 11 else 1.5 if family == 20 else
                     1.25 if family in (53,54) else
                     1.15 if profile == "velocity" and style == 0 else 1)
            velocity = struct.unpack('<3f',uc.mem_read(shell+0x1010,12))
            require(all(abs(v-speed*x)<0.00001 for v,x in zip(velocity,(2,-1,6))),
                    f'launch velocity {family} {style} {velocity}')
            word(attack+0x48,2); combat('contact',attack)
            require(struct.unpack('<H',uc.mem_read(attack+0x38,2))[0]==motion,f'wrong style contact {family} {style} {hold} {motion} got {int.from_bytes(uc.mem_read(attack+0x38,2),"little")}')
            if at_listed_attack:
                power=int.from_bytes(uc.mem_read(attack+0x38,2),'little')
                require(int.from_bytes(uc.mem_read(attack+0x9c,2),'little')==power,'Inconsistent contact power')
                matched.append(dict(name=evolutions[family-1][0],raw=test_raw,style=style,
                                    hold=hold,buffered=queued,power_per_contact=power))
            if family==47:
                for _ in range(64):
                    word(attack+0x48,2)
                    combat('contact',attack)
                    require(uc.mem_read(attack+0x50,2)==bytes([40,0]),'Rathian poison consistency')
            if family in (50,55):
                word(attack+0x48,0x800000)
                uc.mem_write(attack+0x59,bytes([8]))
                combat('contact',attack)
                require(uc.mem_read(attack+0x59,1)==bytes([12]),'Hermitaur Exhaust')
            if at_listed_attack and queued:
                # Change only the hunter's effective attack. Repeated contact
                # dispatch must not compound power or apply an extra rank bonus.
                for bonus in (-10, 6, 15, 30):
                    half(info+0x320,test_raw+bonus)
                    expected=shot_power(test_raw+bonus,standard_mv)
                    if family in (11,21): expected=(expected+1)//3
                    for _ in range(2):
                        combat('contact',attack)
                        for off in (0x38,0x9c):
                            require(int.from_bytes(uc.mem_read(attack+off,2),'little')==expected,
                                    f'Greatbow {family} effective attack {test_raw+bonus}')
                half(info+0x320,test_raw)
            if not evolved and family<=5 and style!=4:
                for step in range(3):
                    half(info+28,26|(step<<5))
                    combat('contact',attack)
                    require(int.from_bytes(uc.mem_read(attack+0x38,2),'little')==motion,
                            'Double-counted Greatbow level')
                half(info+28,26)
            if style==4 and family not in (50,55):
                require(uc.mem_read(attack+0x50,2)==bytes([50 if family==17 else 40,0]),'distilled poison differs')
            if family in (11,21,36,46,49):
                word(attack+0x48,4); half(attack+0x50,5)
                combat('contact',attack)
                require(uc.mem_read(attack+0x50,2)==bytes(2),'Pierce repeated status')
                require(int.from_bytes(uc.mem_read(attack+0x38,2),'little')==motion,'Pierce lost raw')
            word(hunter+0xa0,0); word(hunter+0xa4,0)
            for _ in range(20): combat('tick',hunter)
            if style in (1,2,5) or family in (18,52):
                expected_action = (1,166) if style==2 else (16,12)
                require(struct.unpack('<II',uc.mem_read(hunter+0xa0,8))==expected_action,
                        'missing Greatbow follow-through')
        # One defensive input per draw. Check the protected hit, expiry,
        # insufficient stamina, priority over dodge, and launch-only retreat.
        half(info+30,27)
        uc.mem_write(info+0x4d9,b'\x00')
        half(hunter+0x13d6,75)
        for stamina, delay in ((600,4),(600,15),(600,23),(600,29),(600,30),(85,0)):
            uc.mem_write(hunter+0x13e0,struct.pack('<ff',stamina,600))
            half(hunter+0x2506,16); half(hunter+0x250a,2)
            half(hunter+0xfec,0x4000)
            require(combat('action',hunter,16,2)==2,'brace plant')
            half(hunter+0x13f8,128)
            combat('tick',hunter)
            half(hunter+0x13f8,0)
            for _ in range(delay): combat('tick',hunter)
            require(combat('root_locked',hunter)==1,'brace moved hunter')
            require(combat('action',hunter,1,56)==0xffffffff,'premature recoil')
            require(combat('action',hunter,128,0)==0,'brace blocked pin')
            half(hunter+0xfec,0x32af); word(hunter+0x14a0,0x32af)
            result=0xffffffff if (stamina>=120 and delay<30) or (passive_guard and delay>=11) or (final_armor and delay>=29) else 4
            require(combat('action',hunter,64,4)==result,'wrong brace window')
            half(hunter+0x13f8,128); combat('tick',hunter); half(hunter+0x13f8,0)
            require(uc.mem_read(hunter+0xfec,2)==struct.pack('<H',0x4000) and
                    u32(uc.mem_read(hunter+0x14a0,4),0)==0x4000,'brace changed aim')
            wind=0xffffffff if stamina>=120 and (delay>=30 or (passive_guard and delay>=10) or (final_armor and delay>=28)) else 17
            require(combat('action',hunter,64,17)==wind,'pressure window or charge reuse')
            require(combat('action',hunter,64,12)==12,'second brace in one draw')
            cost=120 if stamina>=120 else 0
            require(uc.mem_read(hunter+0x13e0,4)==struct.pack('<f',stamina-cost),'brace stamina cost')
            for _ in range(charge_ticks//2-2-delay): combat('tick',hunter)
            require(combat('action',hunter,16,0)==0,'brace release')
            half(hunter+0x250a,0); word(hunter+0xa0,0)
            half(hunter+0x13f8,128); combat('tick',hunter); half(hunter+0x13f8,0)
            combat('arrow',shell)
            for _ in range(2): combat('tick',hunter)
            require(not u32(uc.mem_read(hunter+0xa0,4),0),'step buffered before arrow')
            half(hunter+0x13f8,128); combat('tick',hunter); half(hunter+0x13f8,0)
            if stamina>=150:
                require(struct.unpack('<II',uc.mem_read(hunter+0xa0,8))==(1,56),'no recoil step')
            else:
                require(not u32(uc.mem_read(hunter+0xa0,4),0),'low stamina step')
            half(hunter+0x2506,1); half(hunter+0x250a,56)
            combat('tick',hunter)
        checks.append(f'{slide:x}: Greatbow brace timing, cost, single impact, plant lock and recoil')
        # Isolate input timing at the action hook as well as the weapon tick.
        # 4 engine frames per tick in this fixture, two Greatbow ticks.
        def handling_stamina():
            return struct.unpack('<f',uc.mem_read(hunter+0x13e0,4))[0]
        def handling_action(group,action):
            half(hunter+0x2506,group); half(hunter+0x250a,action)
        def handling_edge(mask):
            half(hunter+0x13f8,mask)
            combat('tick',hunter)
            half(hunter+0x13f8,0)
        def requested():
            return struct.unpack('<II',uc.mem_read(hunter+0xa0,8))
        if final_armor:
            # Test the exact simulation boundary, independent of render rate.
            def verify_final_second(style, family, rebound=False):
                uc.mem_write(info+0x4d9,bytes([style]))
                half(info+30,family)
                half(hunter+0x13d6,75)
                half(hunter+0x13f8,0)
                half(hunter+0x1410,0)
                uc.mem_write(hunter+0x1c,struct.pack('<f',2))
                uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
                if rebound:
                    handling_action(1,236)
                    combat('action',hunter,1,236)
                handling_action(16,2)
                require(combat('action',hunter,16,2)==2,'armor plant refused')
                duration = 64 if rebound else 66 if family in (9,51) else 90
                anchor = bytes(uc.mem_read(hunter+0x40,12))
                for tick in range(duration+1):
                    if tick:
                        combat('tick',hunter)
                    require(combat('root_locked',hunter)==1 and
                            uc.mem_read(hunter+0x40,12)==anchor,'armor lost plant')
                    if tick < 24 and rebound:
                        continue  # Existing vault armor covers the replant.
                    active = duration-30 <= tick < duration
                    if tick in (duration-30, duration-1):
                        half(hunter+0x13d6,0)
                        require(combat('action',hunter,64,4)==4,'armor on lethal reaction')
                        half(hunter+0x13d6,39)
                        for group,action in ((64,6),(64,12),(64,25),(128,0),(256,0)):
                            require(combat('action',hunter,group,action)==action,'armor overreach')
                    hp = bytes(uc.mem_read(hunter+0x13d6,2))
                    stamina = handling_stamina()
                    for action in (1,2,3,4,5,17):
                        expected = 0xffffffff if active else action
                        require(combat('action',hunter,64,action)==expected,
                                f'armor boundary style {style} family {family} tick {tick} action {action}')
                    require(handling_stamina()==stamina and uc.mem_read(hunter+0x13d6,2)==hp,
                            'armor changed stamina or HP')
                require(combat('action',hunter,16,0)==0,'armor delayed release')
                handling_action(16,0)
                require(combat('action',hunter,64,4)==4,'armor persisted into recovery')
                handling_action(64,25)
                combat('tick',hunter)
            for test_style in range(6):
                verify_final_second(test_style,27)
            for fast_family in (9,51):
                verify_final_second(0,fast_family)
            verify_final_second(2,27,True)
            uc.mem_write(info+0x4d9,bytes([0]))
            half(info+30,27)
            half(hunter+0x13d6,75)
            uc.mem_write(hunter+0x1c,struct.pack('<f',4))
            checks.append(f'{slide:x}: last 30 ticks of draw armor, six styles, fast and landing, repeated hits, exclusions, HP and root')
        if passive_guard:
            # No Brace button. Check both edges of the pull, spent protection,
            # and GU reactions that must always win. Each plant gets a fresh use.
            for style,frames,reaction,block in (
                    (0,11,4,False), (0,12,4,True), (0,71,17,True), (0,72,4,False),
                    (0,32,6,False), (0,32,12,False), (0,32,25,False),
                    (0,32,1,True), (0,32,5,True), (1,32,4,False), (2,32,17,False),
                    (3,32,2,False), (4,32,3,False), (5,32,4,False)):
                uc.mem_write(info+0x4d9,bytes([style]))
                half(hunter+0x13d6,75)
                half(hunter+0x13f8,0)
                handling_action(16,2)
                uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
                require(combat('action',hunter,16,2)==2,'guard plant refused')
                for _ in range(frames): combat('tick',hunter)
                require(combat('action',hunter,128,0)==0,'guard blocked pin')
                half(hunter+0x13d6,0)
                require(combat('action',hunter,64,4)==4,'guard blocked lethal reaction')
                half(hunter+0x13d6,39)
                stamina=handling_stamina()
                expected=0xffffffff if block else reaction
                require(combat('action',hunter,64,reaction)==expected,
                        f'guard mismatch {style} {frames} {reaction}')
                require(combat('action',hunter,64,reaction)==reaction,'passive guard repeated')
                require(handling_stamina()==stamina and uc.mem_read(hunter+0x13d6,2)==b"\x27\x00",
                        'passive guard changed HP or stamina')
                require(combat('root_locked',hunter)==1,'guard lost root')
                handling_action(64,25)
                combat('tick',hunter)
            uc.mem_write(info+0x4d9,bytes([0]))
            half(hunter+0x13d6,75)
            checks.append(f'{slide:x}: Guild pull-only guard, all styles, single use, heavy and lethal exclusions')
        for reaction,delay in ((12,5),(12,charge_ticks//2-10),(17,charge_ticks//2-8),
                               (12,charge_ticks//2+2),(17,charge_ticks//2+2)):
            handling_action(16,2)
            uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
            require(combat('action',hunter,16,2)==2,'pressure plant')
            half(hunter+0x13f8,128)
            for _ in range(delay):
                combat('tick',hunter)
                half(hunter+0x13f8,0)
            require(combat('action',hunter,64,25)==25,'brace stopped major knockdown')
            require(combat('action',hunter,128,0)==0,'brace stopped pin')
            result=0xffffffff if delay<charge_ticks//2 else reaction
            require(combat('action',hunter,64,reaction)==result,'wrong pressure expiry')
            after_pressure = 0xffffffff if ((passive_guard and 12<=delay<charge_ticks//2) or
                                           (final_armor and 30<=delay<45)) else 4
            require(combat('action',hunter,64,4)==after_pressure,'pressure follow-up mismatch')
            repeated_wind = 0xffffffff if final_armor and 30<=delay<45 else 17
            require(combat('action',hunter,64,17)==repeated_wind,'repeated wind block')
            half(hunter+0x13f8,0)
            require(handling_stamina()==480 and combat('root_locked',hunter)==1,'brace cost or lock')
            handling_action(64,25)
            combat('tick',hunter)
        checks.append(f'{slide:x}: Greatbow single-use pressure guard, roar, wind and full hold expiry')
        if profile == "steadfast":
            # At 60 Hz, the unmodified stance plants for 48 frames and draws for 240.
            uc.mem_write(hunter+0x1c,struct.pack('<f',1))
            for style, frames, gap, stamina, expected in (
                    (0, 40, 0, 600, False), (0, 48, 0, 600, True), (0, 90, 14, 600, True),
                    (0, 90, 15, 600, False), (0, 90, 0, 119, False),
                    (0, 288, 0, 600, False), (1, 90, 0, 600, False)):
                uc.mem_write(info+0x4d9,bytes([style]))
                handling_action(16,2)
                uc.mem_write(hunter+0x13e0,struct.pack('<ff',stamina,600))
                require(combat('action',hunter,16,2)==2,'heavy brace plant')
                for _ in range(frames): handling_edge(0)
                require(combat('action',hunter,64,25)==25,'free knockdown protection')
                half(hunter+0x13f8,128)
                if gap: handling_edge(128)
                for _ in range(gap): handling_edge(0)
                hp = uc.mem_read(hunter+0x13d6,2)
                result = combat('action',hunter,64,25)
                half(hunter+0x13f8,0)
                require(result==(0xffffffff if expected else 25),f'heavy brace {style}/{frames}/{gap}')
                require(uc.mem_read(hunter+0x13d6,2)==hp,'heavy brace changed HP')
                if expected:
                    require(handling_stamina()==540,'heavy brace cost/refund')
                    require(combat('action',hunter,64,25)==25,'second knockdown blocked')
                    require(combat('root_locked',hunter)==1,'knockdown moved hunter')
                handling_action(64,25)
                combat('tick',hunter)
            uc.mem_write(info+0x4d9,bytes([0]))
            checks.append(f'{slide:x}: reaction 25 only on paid Guild Perfect Brace during pull')
        # Measure both sides of the input and follow-up boundaries at 60 Hz.
        uc.mem_write(hunter+0x1c,struct.pack('<f',1))
        follow = 54 if profile in ("handling", "force") else 36
        for gap,hit,second,delay in ((0,4,17,follow-1),(14,12,2,follow-1),(15,12,2,1),
                                     (14,17,4,follow),(0,17,2,4),(16,4,17,4)):
            handling_action(16,2)
            uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
            require(combat('action',hunter,16,2)==2,'perfect plant')
            handling_edge(128)
            require(handling_stamina()==480,'brace entry cost')
            for _ in range(gap): combat('tick',hunter)
            require(combat('action',hunter,64,hit)==0xffffffff,'first brace missed')
            expected=540 if gap<15 else 480
            require(handling_stamina()==expected,'perfect timing threshold')
            require(combat('action',hunter,64,12)==12,'second roar blocked')
            require(combat('action',hunter,128,0)==0,'perfect blocked pin')
            require(combat('action',hunter,64,25)==25,'perfect blocked heavy reaction')
            for j in range(delay): handling_edge(128 if j==0 else 0)
            result=0xffffffff if gap<15 and delay<follow else second
            require(combat('action',hunter,64,second)==result,'wrong bonus stagger window')
            require(combat('action',hunter,64,2)==2,'third hit protected')
            require(handling_stamina()==expected and combat('root_locked',hunter)==1,'repeated credit or lost lock')
            handling_action(64,25); combat('tick',hunter)
        uc.mem_write(hunter+0x1c,struct.pack('<f',4))
        checks.append(f'{slide:x}: Greatbow perfect brace 15-frame boundary, {follow}-frame expiry, single refund and extra stagger')
        if profile in ("handling", "force"):
            # Simulate a real roll, time out its benefit, or interrupt it.
            # Step one logic tick at a time. A queued R release must wait for
            # the full pull even with Perfect Brace midway through the draw.
            uc.mem_write(hunter+0x1c,struct.pack('<f',2))
            for idle, interrupt, plant in ((0, False, 14), (24, False, 24), (0, True, 24)):
                handling_action(1,6)
                combat('tick',hunter)
                if interrupt:
                    require(combat('action',hunter,64,4)==4,'roll suppressed reaction')
                handling_action(1,0)
                for _ in range(idle): combat('tick',hunter)
                handling_action(16,2)
                uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
                require(combat('action',hunter,16,2)==2,'post-roll plant refused')
                anchor = bytes(uc.mem_read(hunter+0x40,12))
                require(combat('action',hunter,16,0)==0xffffffff,'roll skipped draw')
                word(hunter+0xa0,0); word(hunter+0xa4,0)
                for i in range(plant+120):
                    require(requested()==(0,0),'early shot after evade')
                    if i==plant+60:
                        half(hunter+0x13f8,128)
                        require(combat('action',hunter,64,4)==0xffffffff,'brace during pull')
                        half(hunter+0x13f8,0)
                    word(hunter+0x40,0x43340000)
                    combat('tick',hunter)
                    require(combat('root_locked',hunter)==1 and
                            uc.mem_read(hunter+0x40,12)==anchor,'post-roll plant moved')
                require(requested()==(16,0),'post-roll timing or stored draw progress')
                handling_action(64,25); combat('tick',hunter)
                word(hunter+0xa0,0); word(hunter+0xa4,0)
            uc.mem_write(hunter+0x1c,struct.pack('<f',4))
            checks.append(f'{slide:x}: 14/24 tick plant, roll expiry, reaction reset, locked 120 tick pull')
        # Two simulation ticks per fixture tick. Tap R on either side of
        # the 12-tick gate. Verify real action requests, including cancellation.
        word(hunter+0x114c,1)
        half(hunter+0x13f4,0)
        for perfect, mode in ((False,'queue'),(True,'queue'),(True,'early'),(True,'none'),
                              (True,'interrupt'),(False,'conflict'),(True,'no_arrow'),
                              (True,'aim'),(False,'aim'),(True,'sheath')):
            handling_action(16,2)
            uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
            require(combat('action',hunter,16,2)==2,'replant test start')
            if perfect:
                half(hunter+0x13f8,128)
                require(combat('action',hunter,64,4)==0xffffffff,'perfect denied')
                require(combat('action',hunter,64,2)==0xffffffff,'perfect bonus denied')
                half(hunter+0x13f8,0)
            for _ in range(charge_ticks//2): combat('tick',hunter)
            require(combat('action',hunter,16,0)==0,'replant test launch')
            handling_action(16,0)
            if mode!='no_arrow': combat('arrow',shell)
            word(hunter+0xa0,0); word(hunter+0xa4,0)
            recovery=(26 if profile == "recovery" else 32) - (8 if perfect else 0)
            if profile in ("handling", "force", "recovery25"):
                recovery = 18 if perfect else 24
            for tick in range(0,recovery,2):
                require(requested()==(0,0),'replant skipped recovery')
                edge=0
                if tick==recovery-(14 if mode=='early' else 12) and mode!='none':
                    edge=0x60 if mode=='conflict' else 0x40
                if tick==recovery-8:
                    if mode=='interrupt': handling_action(64,4)
                    if mode=='aim': handling_action(16,5)
                    if mode=='sheath': word(hunter+0x114c,0)
                handling_edge(edge)
            want=(16,2) if mode in ('queue','aim') else (16,12) if recovery<32 and mode!='interrupt' else (0,0)
            if mode=='no_arrow': want=(0,0)
            word(hunter+0x114c,1)
            require(requested()==want,f'queued R {mode} perfect {perfect}: {requested()} expected {want}')
            handling_action(1,0)
            word(hunter+0xa0,0); word(hunter+0xa4,0)
            combat('tick',hunter)
            require(requested()==(0,0),'repeated R buffer')
        if profile in ("strafe90", "armor90", "emergency90", "final90", "polish95"):
            # The shell must exist and the plant must be over before a lateral
            # input can move the hunter. Check both directions and a turned shot.
            stride = 24 if final90 else 16
            travel = stride*16
            for stick, case, dt, delta in (
                    (32768, "left", 1, (travel, 0)), (0, "right", 4, (-travel, 0)),
                    (32768, "turned", 2, (0, -travel)), (16384, "forward", 2, (0, 0)),
                    (0, "no arrow", 2, (0, 0)), (0, "neutral", 2, (0, 0)),
                    (0, "interrupt", 2, (0, 0)), (0, "release stick", 2, (-3*stride, 0))):
                handling_action(16,2)
                half(hunter+0x1410,0)
                half(hunter+0x13d6,75)
                uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
                uc.mem_write(hunter+0x1c,struct.pack('<f',2))
                root=struct.pack('<fff',100,25,100)
                uc.mem_write(hunter+0x40,root)
                q=2**-.5 if case=="turned" else 0
                uc.mem_write(hunter+0x50,struct.pack('<ffff',0,q,0,q or 1))
                require(combat('action',hunter,16,2)==2,'strafe plant')
                half(hunter+0x140c,stick)
                half(hunter+0x1410,127 if case!="neutral" else 0)
                for i in range(90):
                    combat('tick',hunter)
                    require(uc.mem_read(hunter+0x40,12)==root,'strafed during draw')
                require(combat('action',hunter,16,0)==0,'strafe launch')
                handling_action(16,0)
                if case!="no arrow": combat('arrow',shell)
                uc.mem_write(hunter+0x1c,struct.pack('<f',dt))
                for frame in range(0,64,dt):
                    if frame==6 and case=="interrupt": handling_action(64,4)
                    if frame==12 and case=="release stick": half(hunter+0x1410,0)
                    combat('tick',hunter)
                    if frame+dt<=6:
                        require(uc.mem_read(hunter+0x40,12)==root,'early strafe')
                x,y,z=struct.unpack('<fff',uc.mem_read(hunter+0x40,12))
                require(abs(x-100-delta[0])<.01 and abs(z-100-delta[1])<.01 and y==25,
                        f'strafe {case}: {x}, {y}, {z}')
                half(hunter+0x1410,0)
                handling_action(64,4)
                combat('tick',hunter)
            uc.mem_write(hunter+0x1c,struct.pack('<f',4))
            checks.append(f'{slide:x}: 90-tick draw and post-launch strafe, both sides, turn, neutral, interruption, release and no shell')
            # Replay shot 6 from the Rathian field run at its actual final yaw.
            # Check the incremental contribution of the weapon even if another
            # system displaces the root before the hit reaction becomes visible.
            def verify_rathian_direction():
                from math import cos, sin, tau
                yaw = 55091
                angle = yaw*tau/65536
                saved = {offset: bytes(uc.mem_read(hunter+offset, size))
                         for offset,size in ((0x1c,4),(0x40,32),(0xfec,2),(0x13d6,2),
                                             (0x13e0,8),(0x140c,6),(0x14a0,4))}
                for side, dt, impact in ((1, 1, False), (-1, 2, False), (-1, 4, False),
                                         (1, 2, True), (-1, 2, True)):
                    handling_action(16,2)
                    half(hunter+0xfec, yaw)
                    half(hunter+0x13d6, 100)
                    half(hunter+0x1410, 0)
                    uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
                    uc.mem_write(hunter+0x1c,struct.pack('<f',2))
                    root = struct.pack('<fff',1916,-15,2921)
                    uc.mem_write(hunter+0x40,root)
                    uc.mem_write(hunter+0x50,struct.pack('<ffff',0,sin(angle/2),0,cos(angle/2)))
                    require(combat('action',hunter,16,2)==2,'Rathian plant')
                    for _ in range(90):
                        combat('tick',hunter)
                        require(uc.mem_read(hunter+0x40,12)==root,'Rathian draw drift')
                    require(combat('action',hunter,16,0)==0,'Rathian launch')
                    handling_action(16,0)
                    combat('arrow',shell)
                    uc.mem_write(hunter+0x1c,struct.pack('<f',dt))
                    half(hunter+0x140c,32768 if side==1 else 0)
                    half(hunter+0x1410,127)
                    for frame in range(0,48,dt):
                        if impact and frame==8:
                            # Synthetic outside push. Do not attribute the push to the stick.
                            uc.mem_write(hunter+0x40,struct.pack('<fff',1939,-25,2996))
                        if impact and frame==10:
                            handling_action(64,25)
                        x,y,z = struct.unpack('<fff',uc.mem_read(hunter+0x40,12))
                        combat('tick',hunter)
                        a,b,c = struct.unpack('<fff',uc.mem_read(hunter+0x40,12))
                        count = sum(3 <= t < 19 for t in range(frame//2,(frame+dt)//2))
                        expected = 0 if impact and frame>=10 else count*side*stride
                        lateral = (a-x)*cos(angle)-(c-z)*sin(angle)
                        forward = (a-x)*sin(angle)+(c-z)*cos(angle)
                        require(abs(lateral-expected)<.01 and abs(forward)<.01 and y==b,
                                f'Rathian direction {side} frame {frame} dt {dt} impact {impact}')
                    half(hunter+0x1410,0)
                    handling_action(64,4)
                    combat('tick',hunter)
                for offset,data in saved.items():
                    uc.mem_write(hunter+offset,data)
            verify_rathian_direction()
            checks.append(f'{slide:x}: Rathian yaw 55091, both sides, 1/2/4 frame steps, external push and hit stop')
        word(hunter+0x114c,0)
        checks.append(f'{slide:x}: Greatbow 120-frame Brace, perfect recovery, late R replant and cancellation')
        for facing,target,strength,expected in ((0,4096,40,2560),(0,-4096,40,-2560),
                (64512,3072,40,1536),(0,4096,80,4096),(0,8192,40,8192),(0,4096,39,0)):
            handling_action(16,2)
            half(hunter+0xfec,facing); half(hunter+0x1410,strength); word(hunter+0xa8,target&65535)
            require(combat('action',hunter,16,2)==2,'fine aim refused')
            require(int.from_bytes(uc.mem_read(hunter+0xfec,2),'little')==expected%65536,'fine heading')
            handling_action(64,4);combat('tick',hunter)
            require(combat('root_locked',hunter)==0,'stale interruption lock')
        half(hunter+0x1410,0)
        handling_action(16,2)
        uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
        require(combat('action',hunter,16,2)==2,'early recoil fixture')
        word(hunter+0xa0,0);word(hunter+0xa4,0)
        for _ in range(charge_ticks//2):combat('tick',hunter)
        require(combat('action',hunter,16,0)==0,'early recoil release')
        handling_action(16,0);combat('arrow',shell)
        uc.mem_write(hunter+0x1c,struct.pack('<f',2))
        handling_edge(128)
        handling_edge(256)
        require(requested()==(0,0),'recoil fired before third recovery tick')
        combat('tick',hunter)
        require(requested()==(1,56),'early step lost to later melee input')
        handling_action(1,56);combat('tick',hunter)
        uc.mem_write(hunter+0x1c,struct.pack('<f',4))
        checks.append(f'{slide:x}: Greatbow fine aim, interruption, source cues, third-tick recoil and input priority')
        for stick,expected in [(39,0x193f),(40,0xdec3),(127,0xdec3)]:
            handling_action(16,2)
            half(hunter+0xfec,0x193f); half(hunter+0x1410,stick)
            word(hunter+0xa8,0xdec3)
            uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
            require(combat('action',hunter,16,2)==2,'ground plant refused')
            word(hunter+0xa8,0x174a)
            half(hunter+0x1410,127)
            half(hunter+0x13f8,128)
            require(combat('action',hunter,64,4)==0xffffffff,'same-frame brace missed')
            require(combat('action',hunter,64,4)==0xffffffff,'missing perfect follow-through')
            require(combat('action',hunter,64,4)==4,'brace repeated on same edge')
            handling_edge(128)
            require(handling_stamina()==540,'perfect refund or double brace debit')
            word(hunter+0xa0,0); word(hunter+0xa4,0)
            require(combat('action',hunter,16,0)==0xffffffff,'early release escaped')
            for i in range(charge_ticks//2-2):
                half(hunter+0xfec,0x529e)
                combat('tick',hunter)
                require(combat('root_locked',hunter)==1 and
                        u32(uc.mem_read(hunter+0x14a0,4),0)==expected,'draw yaw drift')
            require(requested()==(0,0),'shortened normal draw')
            combat('tick',hunter)
            require(requested()==(16,0),f'draw did not finish after {charge_ticks} ticks')
            require(combat('action',hunter,16,0)==0,'launch rejected')
            handling_action(16,0)
            word(hunter+0xa0,0); word(hunter+0xa4,0)
            if stick!=39:
                combat('arrow',shell)
            if stick==127:
                uc.mem_write(hunter+0x13e0,struct.pack('<f',575))
            half(hunter+0x1410,0 if stick==40 else 120)
            handling_edge(256)
            require(requested()==(0,0),'early melee transition')
            handling_edge(128)  # a later B must not steal a committed A
            combat('tick',hunter)
            require(handling_stamina()=={39:540,40:600,127:600}[stick],f"recovery debit or cap {stick} {handling_stamina()} {requested()}")
            require(requested()==((16,8) if stick!=39 else (0,0)),'shot to melee link')
            if stick!=39:
                handling_action(16,8)
                half(hunter+0x4b4,1393); uc.mem_write(hunter+0x3025,b'\x01')
                word(hunter+0x114c,1)
                word(hunter+0xa0,0); word(hunter+0xa4,0)
                handling_edge(64)
                require(requested()==(0,0),'R cut off melee')
                if stick==127:
                    handling_action(64,4);combat('tick',hunter)
                handling_action(1,0)
                combat('tick',hunter)
                require(requested()==((16,2) if stick==40 else (0,0)),'melee buffer lifetime')
                if stick==40:
                    handling_action(16,8)
                    combat('tick',hunter)
                    require(combat('action',hunter,16,6)==6,'unrelated Bow transition changed')
                    half(hunter+0x13f8,64)
                    require(combat('action',hunter,16,6)==2,'R cancel did not plant')
                    half(hunter+0x13f8,0)
                    require(combat('action',hunter,16,0)==0xffffffff,'R cancel skipped draw')
                half(hunter+0x4b4,0x5fe);uc.mem_write(hunter+0x3025,b'\x00')
                word(hunter+0x114c,0)
            handling_action(1,56);combat('tick',hunter)
            half(hunter+0x1410,0)
        checks.append(f'{slide:x}: Greatbow stick heading, {charge_ticks}-tick lock, same-frame brace, recovery and melee links')
        # Normal forced reactions can still break the stance. Exhaustion itself
        # must not move the hunter, bypass the plant, or cause a second shot.
        half(info+30,27)
        half(info+0x320,130)
        uc.mem_write(info+0x4d9,b'\x00')
        for stamina, hold, mv in ((0,0,132),(600,90,132),(600,76,164 if profile in ("power", "draw108", "strafe90", "armor90", "emergency90", "final90", "polish95") else 173 if profile == "force" else 160)):
            uc.mem_write(hunter+0x13e0,struct.pack('<ff',stamina,600))
            uc.mem_write(sound_mgr+0xec,bytes(64*0x24))
            require(combat('action',hunter,16,2)==2,'fatigue plant')
            half(hunter+0x2506,16); half(hunter+0x250a,2)
            word(hunter+0xa0,0)
            for _ in range((charge_ticks+hold)//2-1): combat('tick',hunter)
            require(combat('root_locked',hunter)==1 and u32(uc.mem_read(hunter+0xa0,4),0)==0,
                    'fatigue early release or loss of root lock')
            combat('tick',hunter)
            require(u32(uc.mem_read(hunter+0xa0,4),0)==(0 if hold==76 else 16),'force-release timing')
            require(combat('action',hunter,16,0)==0,'fatigue release')
            half(hunter+0x250a,0); combat('arrow',shell)
            word(attack+0x48,0); combat('contact',attack)
            require(int.from_bytes(uc.mem_read(attack+0x38,2),'little')==shot_power(130,mv),'fatigue damage')
            for _ in range(20): combat('tick',hunter)
        checks.append(f'{slide:x}: stamina depletion, strain, hold limit and lock through release')
        # Inventory is sampled before GU consumes the last unit. Simulate
        # removing it between action commit and projectile creation.
        for family,coat,flags,strength,expected in (
                (27,0,0,0,0),(27,74,0,0,0),(27,4,0,0,0),
                (7,6,4,25,40),(19,6,4,25,40),(52,6,4,25,40),(54,6,4,25,40),
                (27,6,4,8,32),(51,7,1,25,35),(3,7,1,25,35),(27,7,1,10,25),
                (6,9,0x20000,16,32),(48,9,0x20000,16,32),(27,9,0x20000,10,24),
                (11,6,4,5,32),(11,6,4,5,32),(49,7,1,5,25),(21,9,0x20000,5,24)):
            half(info+30,family); half(info+0x320,130)
            word(hunter+0x2b78,coat)
            uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
            half(hunter+0x2506,16); half(hunter+0x250a,2)
            require(combat('action',hunter,16,2)==2,'coating plant')
            require(combat('action',hunter,16,0)==0xffffffff,'shortened draw')
            for _ in range(charge_ticks//2 if family!=51 else charge_ticks//2-12): combat('tick',hunter)
            require(combat('action',hunter,16,0)==0,'coated release')
            word(hunter+0x2b78,74); half(hunter+0x250a,0)
            combat('arrow',shell)
            uc.mem_write(shell+0x40,bytes(uc.mem_read(hunter+0x40,12)))
            word(attack+0x48,flags); half(attack+0x50,strength)
            combat('contact',attack)
            require(int.from_bytes(uc.mem_read(attack+0x50,2),'little')==expected,
                    f'coating amount {family}/{coat}')
            base_power = shot_power(130,standard_mv)
            ammo_power = ((base_power+1)//3 if family in (11,21,49) else
                          (base_power*112+50)//100 if coat==0 else base_power)
            require(int.from_bytes(uc.mem_read(attack+0x38,2),'little')==ammo_power,
                    f'coating power {family}/{coat}')
            if coat==4:
                require(int.from_bytes(uc.mem_read(attack+0x9c,2),'little')==(base_power*135+50)//100,'close range')
                x=struct.unpack('<f',uc.mem_read(hunter+0x40,4))[0]
                uc.mem_write(shell+0x40,struct.pack('<f',x+601))
                combat('contact',attack)
                require(int.from_bytes(uc.mem_read(attack+0x9c,2),'little')==base_power,'distant range')
            if family in (11,21,49):
                for _ in range(3):
                    word(attack+0x48,flags); half(attack+0x50,strength)
                    combat('contact',attack)
                    require(uc.mem_read(attack+0x50,2)==bytes(2),'extra status contact')
            for _ in range(20): combat('tick',hunter)
        checks.append(f'{slide:x}: final coating, close range, specialists and repeated Pierce contacts')
        # Drive the actual linked hooks. dt=4 advances two combat ticks.
        half(info+30,27); half(info+0x320,130)
        def style_ticks(n):
            for _ in range(n): combat('tick',hunter)
        def style_shot(style, mv, *, frames=charge_ticks//2, hold=0, press=-1, post=None, miss=False):
            uc.mem_write(info+0x4d9,bytes([style]))
            uc.mem_write(hunter+0x13e0,struct.pack('<ff',300,600))
            half(hunter+0x2506,16); half(hunter+0x250a,2)
            require(combat('action',hunter,16,2)==2,'style plant')
            for frame in range(frames+hold//2):
                half(hunter+0x13f8,256 if frame==press else 0)
                combat('tick',hunter)
            half(hunter+0x13f8,0)
            require(combat('action',hunter,1,6)==0xffffffff,'style moved during draw')
            require(combat('action',hunter,16,0)==0,f'style release {style}/{frames}')
            half(hunter+0x250a,0); combat('arrow',shell)
            if not miss:
                word(attack+0x48,0)
                for _ in range(2): combat('contact',attack)
                power=int.from_bytes(uc.mem_read(attack+0x38,2),'little')
                require(power==shot_power(130,mv),f'style {style}: power {power}, expected MV {mv}')
            if post:
                word(hunter+0xa0,0)
                style_ticks(2); half(hunter+0x13f8,256); style_ticks(1); half(hunter+0x13f8,0)
                require(struct.unpack('<II',uc.mem_read(hunter+0xa0,8))==post,'style follow-through')
                half(hunter+0x2506,1); half(hunter+0x250a,0)
            style_ticks(20)
        if profile in ("emergency90", "final90", "polish95"):
            def verify_emergency(style, family, elapsed, rebound=False, action=0, tired=False):
                uc.mem_write(info+0x4d9,bytes([style]))
                half(info+30,family)
                half(hunter+0x13d6,75)
                half(hunter+0x13f8,0)
                uc.mem_write(hunter+0x1c,struct.pack('<f',2))
                uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
                if rebound:
                    handling_action(1,236)
                    combat('action',hunter,1,236)
                handling_action(16,2)
                require(combat('action',hunter,16,2)==2,'emergency plant refused')
                anchor=bytes(uc.mem_read(hunter+0x40,12))
                for _ in range(elapsed):
                    combat('tick',hunter)
                require(combat('root_locked',hunter)==1 and
                        uc.mem_read(hunter+0x40,12)==anchor and
                        combat('action',hunter,1,6)==0xffffffff,'moved before release')
                if tired:
                    uc.mem_write(hunter+0x13e0,struct.pack('<f',0))
                result=combat('action',hunter,16,action)
                if elapsed<45 or tired:
                    require(result==0xffffffff,'early emergency shot')
                    combat('tick',hunter)
                    require(combat('action',hunter,16,action)==0xffffffff,'queued tap became emergency')
                else:
                    require(result==action,f'emergency release refused {style}/{family}/{elapsed}')
                    handling_action(16,action)
                    require(combat('action',hunter,64,4)==4,'armor persisted after emergency')
                    combat('arrow',shell)
                    word(attack+0x48,0)
                    combat('contact',attack)
                    power=int.from_bytes(uc.mem_read(attack+0x38,2),'little')
                    require(power==shot_power(130,95),f'emergency contact power {power}')
                    require(combat('action',hunter,16,0)!=0,'duplicate emergency shot')
                handling_action(64,25)
                combat('tick',hunter)
            for boundary in (44,45):
                for test_style in range(6):
                    verify_emergency(test_style,27,boundary)
                for fast_family in (9,51):
                    verify_emergency(0,fast_family,boundary)
                verify_emergency(2,27,boundary,True)
            verify_emergency(0,27,89,action=1)
            verify_emergency(0,27,60,tired=True)
            verify_emergency(0,9,65)
            verify_emergency(2,27,63,True)
            uc.mem_write(info+0x4d9,bytes([0]))
            half(info+30,27)
            uc.mem_write(hunter+0x1c,struct.pack('<f',4))
            checks.append(f'{slide:x}: emergency release boundaries, lock, armor exit, 95 MV and no duplicate')
        style_shot(0,219 if profile == "force" else 190,hold=76,press=charge_ticks//2+14)
        style_shot(0,164 if profile in ("power", "draw108", "strafe90", "armor90", "emergency90", "final90", "polish95") else 173 if profile == "force" else 160,hold=76,press=charge_ticks//2+2)
        style_shot(0,132,hold=90,press=charge_ticks//2+14)
        uc.mem_write(hunter+0x2758,struct.pack('<6H',0,235,0,250,250,0))
        style_shot(1,175,post=(16,8))
        require(struct.unpack('<3H',uc.mem_read(hunter+0x2758,6))==(30,250,0),'Art cap or repeat credit')
        style_shot(2,175,post=(1,166))
        uc.mem_write(info+0x4d9,bytes([3]))
        combat('action',hunter,1,6)
        style_shot(3,195)
        combat('action',hunter,1,171)
        style_ticks(61)
        style_shot(3,195)
        combat('action',hunter,1,171)
        style_shot(3,210,frames=32)
        style_shot(3,195)
        style_shot(4,165,hold=16)
        # Place one ally at the radius, one just outside, and a third in
        # a different area. Test the cap and a double dispatch together.
        group_saved=bytes(uc.mem_read(actors+32,12))
        x,y,z=struct.unpack('<fff',uc.mem_read(hunter+0x40,12))
        area=uc.mem_read(hunter+0x1054,1)[0]
        allies=[0x20082000,0x20086000,0x2008a000]
        for i,ally in enumerate(allies):
            word(actors+32+4*i,ally); half(ally+0x13d6,50)
            uc.mem_write(ally+0x1054,bytes([area ^ int(i==2)]))
            uc.mem_write(ally+0x40,struct.pack('<fff',x+[1200,1201,0][i],y,z))
            uc.mem_write(ally+0x13e0,struct.pack('<ff',550,600))
        style_shot(4,175,press=18)
        require([struct.unpack('<f',uc.mem_read(a+0x13e0,4))[0] for a in allies]==[600,550,550],
                'support radius, area or stamina cap')
        uc.mem_write(actors+32,group_saved)
        require(uc.mem_read(hunter+0x13e0,4)==struct.pack('<f',450+60),'support double credit')
        style_shot(4,175,press=18)
        require(uc.mem_read(hunter+0x13e0,4)==struct.pack('<f',300+60),'support duplication')
        style_shot(5,190,press=18,miss=True)
        require(uc.mem_read(hunter+0x13e0,4)==struct.pack('<f',210+60),'stance stamina')
        style_shot(5,190,press=18)
        style_shot(5,205,frames=32,press=18)
        style_shot(5,190)
        uc.mem_write(info+0x4d9,bytes([0]))
        checks.append(f'{slide:x}: all six Greatbow styles, counter expiry, Art cap, missed stance, support spending and ally radius')
        # Model simultaneous local actor state only. This does not test LDN transport.
        saved_party=[bytes(uc.mem_read(a,0x3800)) for a in allies]
        for i,a in enumerate(allies):
            word(actors+32+4*i,a)
            gear=a+0x3000
            uc.mem_write(gear,bytes(0x500))
            word(a+0x13c4,gear); half(gear+28,26 if i<2 else 17); half(gear+30,1+i)
            half(a+0x2506,16); half(a+0x250a,2); half(a+0x13f8,0)
            uc.mem_write(a+0x13e0,struct.pack('<ff',600,600))
            uc.mem_write(a+0x1c,struct.pack('<f',2))
            if i<2:require(combat('action',a,16,2)==2,'party plant refused')
        first,second,ordinary=allies
        def party_locks():
            return [combat('root_locked',a) for a in allies]
        require(party_locks()==[1,1,0],'party plant leaked into Bow')
        half(first+0x13f8,128)
        require(combat('action',first,64,4)==0xffffffff,'party brace failed')
        require(combat('action',second,64,4)==4,'party brace shared across hunters')
        half(second+0x2506,64); half(second+0x250a,4); combat('tick',second)
        require(party_locks()==[1,0,0],'one interruption unlocked another hunter')
        word(actors+32,ordinary)
        require(combat('root_locked',ordinary)==0,'replacement inherited lock')
        word(actors+32,first)
        require(combat('root_locked',first)==0,'stale party slot lock')
        for a,saved in zip(allies,saved_party):uc.mem_write(a,saved)
        uc.mem_write(actors+32,group_saved)
        checks.append(f'{slide:x}: Greatbow party slot reuse, independent locks, brace and ordinary Bow')
        # Equip three distinct ranks via the actual Art ID fields. Requests
        # use the Art action group, then the trampoline selects the Bow draw.
        word(hunter+0x2b78,74)
        half(info+30,1)
        for tier in range(3):
            half(info+28,26+(tier<<5))
            ids=[71+tier,74+tier,77+tier]
            uc.mem_write(info+0x240,struct.pack('<3H',*ids))
            for n,art in enumerate(ids):
                half(hunter+0x2506,1); half(hunter+0x250a,0)
                uc.mem_write(hunter+0x13e0,struct.pack('<ff',600,600))
                uc.mem_write(hunter+0x2758,struct.pack('<6H',*([600]*6)))
                half(hunter+0x13f8,[1,8,2][n])
                if tier:
                    half(info+28,26)
                    require(combat('action',hunter,16,29)==0xffffffff,'stale locked Art')
                    require(uc.mem_read(hunter+0x2758,6)==struct.pack('<3H',600,600,600),'locked gauge')
                    half(info+28,26+(tier<<5))
                require(combat('action',hunter,16,29)==2,'Art plant request')
                require(struct.unpack('<3H',uc.mem_read(hunter+0x2758,6))==
                        tuple(0 if j==n else 600 for j in range(3)),'wrong Art spent')
                half(hunter+0x2506,16); half(hunter+0x250a,2)
                half(hunter+0x13f8,[8,2,1][n])
                require(combat('action',hunter,16,29)==0xffffffff,'stacked Arts')
                half(hunter+0x13f8,0)
                if profile in ("emergency90", "final90", "polish95"):
                    style_ticks(24)
                    require(combat('action',hunter,16,0)==0xffffffff,'emergency consumed Art')
                    style_ticks(charge_ticks//2-24)
                else:
                    style_ticks(charge_ticks//2)
                require(combat('action',hunter,16,0)==0,'Art release')
                uc.mem_write(shot+0x21,bytes([1,15 if n!=1 else 1]))
                call(tfbase+r['symbols']['ff_gb_pattern'],[shot])
                require(uc.mem_read(shot+0x22,1)[0]==(15 if n==1 else 1),'Art packet pattern')
                half(hunter+0x250a,0); combat('arrow',shell)
                if n==0:
                    require(struct.unpack('<f',uc.mem_read(shell+0x1014,4))[0]>0,'Heavenfall launch')
                    style_ticks(2)
                    require(struct.unpack('<f',uc.mem_read(shell+0x1014,4))[0]<0,'Heavenfall descent')
                credit=struct.pack('<3H',13,21,32)
                uc.mem_write(hunter+0x2758,credit)
                word(attack+0x48,0); combat('contact',attack,0)
                uc.mem_write(hunter+0x2758,struct.pack('<3H',500,511,521))
                style_ticks(1)
                require(uc.mem_read(hunter+0x2758,6)==credit,'Art hits must not recharge Arts')
                power=shot_power(130,[245+35*tier,100+15*tier,145+15*tier][n])
                require(int.from_bytes(uc.mem_read(attack+0x38,2),'little')==power,'Art rank power')
                if n==0:
                    require(int.from_bytes(uc.mem_read(attack+0x9c,2),'little')==2*power,'part damage')
                if n==1:
                    for j in range(4):
                        word(attack+0x48,4); half(attack+0x50,90)
                        combat('contact',attack,0)
                        reduced=shot_power(130,50+10*tier)
                        require(int.from_bytes(uc.mem_read(attack+0x38,2),'little')==reduced,'Siegebreaker repeat power')
                        require(not u32(uc.mem_read(attack+0x48,4),0)&4,'repeat coating')
                style_ticks(20)
        half(info+28,26); half(info+30,27)
        checks.append(f'{slide:x}: Siegebreaker first and repeated hits, locked Art rejection')
        uc.mem_write(info+0x240,bytes(6))
        checks.append(f'{slide:x}: all nine Greatbow Art ranks, motion, charges, descent and part power')
        # An equipped, idle bow still updates its loose string after recovery.
        # The tip of the upper limb turns with joint 1 as the bow unfolds.
        part, joints = 0x20070000, 0x20072000
        word(hunter+0x23a0,part); word(part+0x490,6); word(part+0x494,joints)
        word(part+0x13cc,8); word(hunter+0x498,0x20073000); word(hunter+0x494,0x20074000)
        identity=[1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.]
        uc.mem_write(joints+16,struct.pack('<16f',*identity))
        for sign in (-1,1):
            upper=identity.copy()
            upper[5]=upper[10]=sign
            upper[13:15]=[14.8,6.5]
            uc.mem_write(joints+176,struct.pack('<16f',*upper))
            uc.mem_write(joints+400,struct.pack('<3f',-20,-50,45))
            combat('plant_grip',part,hunter)
            local=struct.unpack('<3f',uc.mem_read(joints+400,12))
            expected=(-.96+.65,(-85.56+14.8-sign*71.83)/2+1.9,
                      (7.5+6.5+sign)/2+123.2)
            require(max(abs(a-b) for a,b in zip(local,expected))<.001,
                    'idle string did not return to the line between the limb tips')
        checks.append(f'{slide:x}: released string stays straight as the upper limb rotates')
        if profile == "polish95":
            # Exercise the render hook independently of the game-only PEL
            # spawner. Use the same four-slot layout as Greatbow Feedback.
            state=next(a for a in (tfbase+172984+i*396 for i in range(4))
                       if u32(uc.mem_read(a,4),0)==hunter)
            snapshot=bytes(uc.mem_read(state,396))
            uc.mem_write(0x20074000+16,struct.pack('<16f',*identity))
            uc.mem_write(state+24,struct.pack('<7f',0,0,0,0,0,0,1))
            uc.mem_write(state+56,struct.pack('<I3f',1,100,120,0))
            word(state+4,4); word(state+184,1); word(state+100,0)
            def render_grip():
                uc.mem_write(part+64,struct.pack('<8f',0,0,0,0,0,0,0,1))
                combat('plant_grip',part,hunter)
                return struct.unpack('<f',uc.mem_read(part+64,4))[0]
            require(render_grip()==100,'grip slipped before shell spawn')
            require(abs(struct.unpack('<f',uc.mem_read(joints+404,4))[0]-expected[1])>1,
                    'string came loose before shell launch')
            word(state+184,0); word(state+100,1)
            for age in range(6):
                word(state+192,age+1 if age<5 else 0)
                word(state+8,age+1)
                x=24*max(0,age-2)
                uc.mem_write(hunter+64,struct.pack('<3f',x,0,0))
                t=1-age/5
                weight=t*t*(3-2*t)
                require(abs(render_grip()-(100+x)*weight)<.001,'grip recovery or lateral tracking')
                hand=struct.unpack('<f',uc.mem_read(joints+720,4))[0]
                require(abs(hand+17*(1-weight))<.001,'hand and grip easing disagree')
                local=struct.unpack('<3f',uc.mem_read(joints+400,12))
                require(max(abs(a-b) for a,b in zip(local,expected))<.001,'release string lag')
            word(state+4,2);render_grip()
            word(state+4,0);word(hunter+0x494,0);render_grip()
            word(hunter+0x494,0x20074000);render_grip()
            require(struct.unpack('<3f',uc.mem_read(joints+720,12))==(-17,-18,-30),
                    'lost grip reset after interruption')
            # On flat terrain the 1.65x limb used to dip below the boots
            # as soon as the shorter carry motion took over.
            handling_action(1,0)
            word(hunter+0x114c,1)
            uc.mem_write(hunter+0x2505,b'\0')
            uc.mem_write(part+0x60,struct.pack('<f',1.65))
            uc.mem_write(0x20074000+68,struct.pack('<f',100))
            render_grip()
            x,y,z,w=struct.unpack('<4f',uc.mem_read(part+80,16))
            tip_y=100+1.65*(-108.38641*(1-2*(x*x+z*z))+16*(y*z-w*x))
            require(4<=tip_y<10 and abs(x*x+y*y+z*z+w*w-1)<.0001,
                    'carry tip clearance or rotation normalization')
            require(struct.unpack('<3f',uc.mem_read(part+64,12))==(0,0,0),'carry moved grip')
            for action in (0,5,12):
                handling_action(16,action)
                render_grip()
                require(struct.unpack('<4f',uc.mem_read(part+80,16))==(x,y,z,w),
                        'lost tip clearance during return to idle')
            uc.mem_write(hunter+0x2505,b'\2')
            render_grip()
            require(struct.unpack('<4f',uc.mem_read(part+80,16))==(0,0,0,1),'airborne carry override')
            uc.mem_write(state,snapshot)
            checks.append(f'{slide:x}: v0.9.5 shell-timed string, moving grip, interrupted pose reset')
        checks.append(f'{slide:x}: base and final forms in six Greatbow styles plant, lock, release, and resolve arrow contact')
        checks.append(f'{slide:x}: 21 final forms at listed raw plus manual precision, overdraw and Adept shots')
        if final90:
            checks.append(f'{slide:x}: v0.9.0 +10 affinity, 125% arrow power, 384-unit strafe')
        traces.append({'main_slide':hex(slide),'greatbow_contacts':matched,'entries_observed':sorted(set(visited)),
                       'main_relative_relocations':nrel,'main_symbol_relocations_not_exercised':ignored})
    result={'status':'passed','full_game_tested':False,'playable':False,'native_instructions_executed':True,
        'resource_manager':'synthetic manager with decoded supplied DB rows',
        'tests':checks,'slides':traces,'nso_sha256':r['nso_sha256'],
        'scope':'equipment pages, icons, title, equipment and recipe getters, worn slot, actor mapping, relocated continuation, packed record and slot classifiers, and player-info switch'}
    report.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('build','baseline','main','resident','report'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--generated',type=Path,help='Directory containing the shared integration catalog JSON files')
    a=p.parse_args();validate(a.build,a.baseline,a.main,a.resident,a.report,a.generated)


