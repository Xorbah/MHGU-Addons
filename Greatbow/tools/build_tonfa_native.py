"""Link Tonfa's native lookup module and compose the exact MS Test02 callbacks.

Produces development modules for the isolated smithy test. Combat, equipped
model binding and coordinated save migration remain unfinished.
"""
import argparse
import json
from pathlib import Path
import subprocess
from build_test_addon import NSO,GAP,DE_SPAN,BRIDGE,branch,branch_target,put32,elf_text_symbols,u32,encode_immediate
from bind_gu import ROOT,MAIN_SHA,require,sha
from audit_mods import records
import struct
import nso
from weapon_icons import layout as icon_layout, reservations

BALANCE_PROFILES = ("control", "damage", "velocity", "recovery", "guard", "precision", "handling", "force", "pivot", "recovery25", "guard185", "steadfast", "power", "draw108", "strafe90", "armor90", "emergency90", "final90", "polish95")

def build(baseline,main,zig,output,balance="control"):
    if balance not in BALANCE_PROFILES:
        raise ValueError("Unknown Greatbow balance profile")
    require(not output.exists(),'Use a fresh output folder')
    require(sha(main.read_bytes())==MAIN_SHA,'Wrong GU executable')
    r=json.loads((baseline/'build_report.json').read_text())
    require(r['starter_name_override'] and r['ms_span']==0x80000,'Expected MS Test02 baseline')
    mod=baseline/r['mod_folder'];msraw=(mod/'exefs/subsdk2').read_bytes()
    for name,h in r['runtime_files'].items():
        require(sha((mod/'exefs'/name).read_bytes())==h,'Modified baseline '+name)
    output.mkdir(parents=True)
    image=nso.flat(main.read_bytes())[0]
    routes=[(0x2e85bc,'ff_greatbow_ground_height',0xe3020505),
            (0x277848,'ff_art_eligible',0xe3a000ff),
            (0x524040,'ff_art_unlocked',0xe1a022a1),
            (0x28794c,'ff_art_resource',0xe2871077),
            (0x639820,'ff_gb_art_label',0xe58d0000),
            (0x29c374,'ff_greatbow_displacement',0xe3030274),
            (0x307858,'ff_greatbow_grip_entry',0xe30103d8),
            (0x308664,'ff_greatbow_joint_scale',0xe5841060),
            (0xdb8a0,'ff_greatbow_affinity',0xe2400007),
            (0xdb99c,'ff_greatbow_element',0xe3500016),
            (0xdba70,'ff_greatbow_power',0xe3500016),
            (0x43224,'ff_greatbow_aim_streak_entry',0xe92d4830),
            (0x45400,'ff_greatbow_arrow_pose',0xe5940000),
            (0x479250,'ff_greatbow_arrow_init',0xe5d61020),
            (0x4784d0,'ff_gb_pattern_entry',0xe1a06001),
            (0xdc890,'ff_bow_arc',0xe3500011),
            (0xdc900,'ff_bow_charge',0xe3500011),
            (0xdc974,'ff_bow_pattern',0xe3500011),
            (0xdc9ec,'ff_bow_coating',0xe3500011),
            (0x2ab670,'ff_greatbow_action_entry',0xe92d47f0),
            (0x170968,'ff_greatbow_hit_entry',0xe92d41f0),
            (0x288954,'ff_greatbow_parts_update',0xe92d4ff0),
            (0xdaea4,'ff_class_tramp',0xe59f1008),
            (0xdae70,'ff_worn_slot_tramp',0xe7910100),
            (0x4af910,'ff_preview_setup',0xe3500006),
            (0x4ad960,'ff_preview_scene',0xe5941048),
            (0x4adc4c,'ff_preview_pose',0xe5940048),
            (0x4adc9c,'ff_preview_offhand',0xe5940048),
            (0x4addd0,'ff_preview_actor',0xe5940048),
            (0x2874d4,'ff_view_model_tramp',0xe350000e),
            (0x6f8864,'ff_list_icon_tramp',0xe7d10000),
            (0x57ea0c,'ff_count_first_weapon',0xe350000e),
            (0x57ea54,'ff_count_first_category',0xe3510011),
            (0x57eaf4,'ff_count_second_weapon',0xe350000e),
            (0x57eb3c,'ff_count_second_category',0xe3570011),
            (0x57f1b4,'ff_detail_page_tramp',0xe351000e),
            (0x57eed4,'ff_detail_filter_tramp',0xe350000e),
            (0x286c08,'ff_model_file_tramp',0x10800004),
            (0x173ed8,'ff_element_hit_tramp',0xeddd8a14),
            (0x17708c,'ff_hunter_element_tramp',0xed9dfa14),
            (0x57f000,'ff_compare_filter_tramp',0xe350000e),
            (0x57ef20,'ff_detail_category_tramp',0xe3520011),
            (0x57f050,'ff_compare_category_tramp',0xe3570011),
            (0x56eb88,'ff_icon_range_tramp',0xe3500015),
            (0x560c64,'ff_equipment_icon',0xe7d00001),
            (0x560c98,'ff_equipment_icon',0xe7d00001),
            (0x6eb80c,'ff_item_list_icon',0xe7d10000),
            (0x6fe3dc,'ff_item_detail_icon',0xe7d00001),
            (0x700610,'ff_shop_row_icon',0xe7d10000),
            (0x70179c,'ff_shop_panel_icon',0xe7d10000),
            (0x7029e8,'ff_shop_detail_icon',0xe7d10000),
            (0x70b2b4,'ff_shop_item_icon',0xe7d10000),
            (0x560918,'ff_icon_rect',0xe3510016),
            (0x6f8678,'ff_forge_panel_tramp',0xe2861002),
            (0x58b9d8,'ff_forge_header_tramp',0xe1a00008),
            (0x6fb240,'ff_forge_box_tramp',0xe350000e),
            (0x6f95ec,'ff_forge_level_tramp',0xe352000e),
            (0x6fbf68,'ff_forge_preview_tramp',0xe3500015),
            (0x26ee78,'ff_record_kind_tramp',0xe2400007),
            (0x145b74,'ff_slot_kind_tramp',0xe1a00005),
            (0x3c1830,'ff_info_tramp',0xe2400007),
            (0xdb7f4,'ff_attack_kind_tramp',0xe2400007),
            (0xdb408,'ff_visual_kind_tramp',0xe2400001),
            (0x13f048,'ff_record_range_tramp',0xe3520017),
            (0x13f060,'ff_entry_tramp',0xe92d4830)]
    previous_ips=next((mod/'exefs').glob('*.ips')).read_bytes()
    occupied={a-256+i for a,b in records(previous_ips) for i in range(len(b))}
    for at,name,word in routes:
        require(u32(image,at)==word,'Native precondition differs: '+name)
        require(not occupied.intersection(range(at,at+4)),'Existing hook conflict: '+name)
    icons_only = reservations()
    layout=output/'layout.inc'
    layout.write_text(f'.equ FF_MAIN_GAP, 0x{GAP+DE_SPAN+r["ms_span"]:x}\n'
        f'.equ FF_MS_SPAN, 0x{r["ms_span"]:x}\n'
        f'.equ FF_PREVIOUS_BASE, 0x{r["bridge_symbols"]["fw_starter_base"]:x}\n'
        f'.equ FF_PREVIOUS_LEVEL, 0x{r["bridge_symbols"]["fw_starter_level"]:x}\n'
        f'.equ FF_PREVIOUS_FILE, 0x{r["bridge_symbols"]["fw_file_id"]:x}\n'
        f'.equ FF_PREVIOUS_TEXT, 0x{r["bridge_symbols"]["fw_text_loaded"]:x}\n'
        f'.equ FF_CLASS_LITERAL, 0x{u32(image,0xdaeb4):x}\n' + icon_layout(icons_only))
    common=[str(zig.resolve()),'cc','-target','arm-linux-musleabihf','-mcpu=cortex_a57','-marm',
        '-O2','-ffreestanding','-fno-builtin','-fno-stack-protector','-fPIC','-fvisibility=hidden',
        '-ffunction-sections','-fdata-sections','-Wall','-Wextra','-Werror','-I',str(output.resolve())]
    objects=[]
    sources=['tonfa_native_start.S','tonfa_routes.S','tonfa_native.c','tonfa_equipment.c','magnet_catalog.c','greatbow_native.c','greatbow.c','greatbow_combat.c']
    for source in sources:
        obj=output/(source+'.o')
        # Keep the Greatbow code within the resident module's fixed page budget.
        opt=['-Oz'] if source.endswith('.c') else []
        if source in ("greatbow.c", "greatbow_combat.c"):
            opt.append("-flto")
        if source == 'tonfa_routes.S' and balance in ('handling', 'force', 'pivot', 'recovery25', 'guard185', 'steadfast', 'power', 'draw108', 'strafe90', 'armor90', 'emergency90', 'final90', 'polish95'):
            opt.append("-DGB_COMPACT_RESUME=1")
        if balance == "polish95" and source == "greatbow_combat.c":
            opt.append("-DGB_TEST_POLISH95=1")
        if balance in ("final90", "polish95") and source in ("greatbow_native.c", "greatbow.c", "greatbow_combat.c"):
            opt.append("-DGB_TEST_FINAL90=1")
        elif source == 'greatbow_combat.c' and balance != "control":
            opt.append("-DGB_TEST_"+balance.upper()+"=1")
        subprocess.run(common+opt+['-c',str(ROOT/'module'/source),'-o',str(obj)],check=True)
        objects.append(str(obj))
    elf=output/'tonfa_native.elf'
    subprocess.run(common+['-nostdlib','-shared','-Wl,-T,'+str(ROOT/'module/tonfa_native.ld'),
        '-Wl,--hash-style=sysv','-Wl,-z,norelro','-Wl,-z,max-page-size=4096','-Wl,--no-undefined',
        *objects,'-o',str(elf)],check=True)
    _,symbols=elf_text_symbols(elf.read_bytes())
    raw=nso.elf2nso(elf.read_bytes());tf=NSO(raw)
    require(all(info==23 for off,info in tf.rels),'Unexpected loader relocation kind')
    ms=NSO(msraw);changes=[]
    # In beta.7.5 the last 256 KiB of original RX text is the generated
    # hookwin_asm branch window. Test02's bridge starts immediately after it.
    require(sha(msraw)=='3deab9e838f188907139b310793303a548b121151ab799c2a37f16e8411a452d',
            'Unknown MS Test02 branch window layout')
    span=0x40000
    window=BRIDGE-span
    ms_gap=GAP+DE_SPAN
    gap=ms_gap+r['ms_span']
    entries=[]
    for at,name,_ in routes:
        off=window+(at+8-ms_gap-window)%span
        require(u32(ms.image,off)==0,'MS branch window slot occupied: '+name)
        put32(ms.image,off,branch(off,r['ms_span']+symbols[name],False))
        entries.append((off,name))
    for key,symbol in [('file_id','ff_tonfa_file_id'),('base','ff_native_base'),('base_find','ff_native_base'),('level','ff_native_level'),('text','ff_forge_text')]:
        at=r['callbacks']['ms'][key]['callsite']
        target=r['ms_span']+symbols[symbol]
        old=bytes(ms.image[at:at+4]);put32(ms.image,at,branch(at,target,True))
        changes.append({'callback':key,'callsite':at,'target_symbol':symbol,
                        'before':old.hex(),'after':bytes(ms.image[at:at+4]).hex()})
    for site,old_target,symbol in [(0x6fc,0x4ae0,'ff_forge_create'),(0x780,0x4af8,'ff_forge_process'),
                                   (0xfd4,0x4b10,'ff_forge_count')]:
        word=u32(ms.image,site)
        require(word>>24==0xeb and branch_target(word,site)==old_target,'Unexpected smithy callback')
        put32(ms.image,site,branch(site,r['ms_span']+symbols[symbol],True))
    (output/'subsdk3.integration-only').write_bytes(raw)
    # Retain the exact merged patch, adding only nonoverlapping route entries.
    merged={a+i:v for a,b in records(previous_ips) for i,v in enumerate(b)}
    # The category order sits immediately before the message IDs in beta.7.5.
    # Give the extra entry its own space inside the checked unused branch window.
    order=bytes([7,14,8,18,9,19,10,16,15,21,20,13,11,17,12])
    require(ms.image[0x68981:0x68990]==order,'Unexpected MS category order')
    new_order=0x14000
    require(not any(ms.image[new_order:new_order+17]),'Occupied category table slot')
    ms.image[new_order:new_order+17]=order[:14]+bytes([26,12,25])
    label=0x68990+15*2
    require(ms.image[label:label+2]==bytes([206,0]),'Unexpected spare category label')
    require(ms.image[label+2:label+4]==bytes([206,0]),'Unexpected Greatbow category label')
    magnet_label=struct.unpack_from('<H',ms.image,label-2)[0]
    struct.pack_into('<HHH',ms.image,label-2,208,magnet_label,207)
    icons=bytes.fromhex('3738393a3b3c3d3e4345443f414279464749484a00')
    require(ms.image.count(icons)==1,'Category icons differ')
    icon_index=ms.image.index(icons)
    ms.image[icon_index+14:icon_index+17]=bytes([123,icons[14],122])
    def replace_main_word(at,expected,value):
        before=bytes(merged.get(at+256+i,image[at+i]) for i in range(4))
        require(u32(before,0)==expected,'Unexpected main word at '+hex(at))
        for i,v in enumerate(struct.pack('<I',value)): merged[at+256+i]=v
    # Both menu counts and the list builder iterate IDs starting at one.
    # Their existing 191-word allocation has room for exactly one extra Art.
    for site in (0x548d20,0x54a630,0x54a664,0x54ac40):
        replace_main_word(site,0xe35600bf,0xe35600c0)
    for site in (0x548d54,0x54ac80):
        replace_main_word(site,0xe35500bf,0xe35500c0)
    # Omit the donor test-kit's unsolicited Magnet Spike grant after loading
    # a hunter's box. Restore the retail load continuation on this build.
    require(u32(image,0x3e7804)==0xe59f013c,'Unexpected box-load instruction')
    replace_main_word(0x3e7804,0xe28ff796,0xe59f013c)
    pc=0x6f2cec+8
    replace_main_word(0x6f2da8,ms_gap+0x68981-pc,ms_gap+new_order-pc)
    replace_main_word(0x1650080,0x0509000f,0x05090011)
    (output/'subsdk2.integration-only').write_bytes(ms.serialize())
    route_report=[]
    for (at,name,word),(off,_) in zip(routes,entries):
        target=ms_gap+off;delta=target-at-8
        patch=struct.pack('<I',0xe28ff000|encode_immediate(delta))
        for i,v in enumerate(patch):merged[at+256+i]=v
        route_report.append({'site':at,'target':name,'precondition':hex(word),'ms_window_rva':off})
    # The native sharpness accessor rejects types above 21 before its melee mask.
    # Permit type 25 through both gates so its own level row supplies sharpness.
    for address, original, replacement in ((0xdb914, 0xe3500015, 0xe3500019),
                                           (0xdb924, 0xe340203d, 0xe340223d)):
        require(u32(image,address)==original, 'Unexpected sharpness getter')
        for offset,value in enumerate(struct.pack('<I',replacement),address+0x100):
            require(offset not in merged or merged[offset]==image[offset-0x100],
                    'Sharpness gate conflicts with the installed baseline')
            merged[offset]=value
    ips=bytearray(b'IPS32');positions=sorted(merged);i=0
    while i<len(positions):
        start=positions[i];block=bytearray([merged[start]]);i+=1
        while i<len(positions) and positions[i]==start+len(block) and len(block)<65535:
            block.append(merged[positions[i]]);i+=1
        ips+=struct.pack('>IH',start,len(block))+block
    ips+=b'EEOF';(output/'main.integration-only.ips').write_bytes(ips)
    report={'installable':False,'playable':False,'status':'native lookup integration built',
        'baseline_mod_folder':r['mod_folder'],'main_sha256':MAIN_SHA,
        'main_gap':GAP+DE_SPAN+r['ms_span'],'previous_module_span':r['ms_span'],
        'icon_only_reservations': icons_only,
        'module_span':tf.size,'relative_relocations':len(tf.rels),'changes':changes,'native_routes':route_report,
        'symbols':{k:v for k,v in symbols.items() if k.startswith('ff_')},
        'sources':{s:sha((ROOT/'module'/s).read_bytes()) for s in sources},
        'elf_sha256':sha(elf.read_bytes()),'nso_sha256':sha(raw),
        'limitations':['Smithy category and donor recipe require runtime verification','Actor class is mapped; custom actor resources are not bound',
                      'Combat and save modules not connected','Full game not launched']}
    report["greatbow_balance"] = balance
    report["sources"]["greatbow_balance.h"] = sha((ROOT/"module/greatbow_balance.h").read_bytes())
    (output/'build_report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('baseline','main','zig','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument("--greatbow-balance", choices=BALANCE_PROFILES, default="control",
                   help="Isolated test build only. Defaults to unchanged combat.")
    a=p.parse_args();build(a.baseline,a.main,a.zig,a.output,a.greatbow_balance)









