"""Build private paired Tonfa archives and the material-gated forge definitions."""
from weapon_upgrade_tree import attach_upgrade_tree
import argparse
import csv
import json
import re
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image
from bind_gu import ROOT, bind_material_paths, read_arc, read_table, validate_asset, require, sha
import arcpack
import mod
import tex

# Permanent isolated type-25 equipment IDs and paired model slots for the first direct forges.
FORGES = {'352C':(2,50),'3546':(3,13),'383C':(4,28),'3BC8':(5,30),'3CE5':(6,32),'3FE6':(7,51)}
MOD,MRL,TEX=0x58a15856,0x2749c8a8,0x241f5deb

def build(game, overlay, stage, kit, out):
    rows=json.loads((ROOT/'generated/frontier_tonfa_recipes.json').read_text(encoding='utf8'))
    require({k for k,r in rows.items() if r['forge']['verified']}==FORGES.keys(),'Review changed direct forge roster')
    models={r['model']:FORGES[k][1] for k,r in rows.items() if k in FORGES}
    source=json.loads((kit/'reference/roster.json').read_text(encoding='utf8'))
    families={r['frontier_model']:r['family_id'] for r in source}
    table={n:b for n,t,b in read_arc((game/'data/romfs/nativeNX/loc/arc/resident.arc').read_bytes())}
    used={struct.unpack_from('<H',row,4)[0] for row in read_table(table[r'table\weapon11BaseData'],34)}
    hand_index=json.loads((stage/'index.json').read_text())
    stock=overlay/'Petrified Tonfa Combat/romfs/nativeNX/arc/weapon/w11/004.arc'
    template=read_arc(stock.read_bytes())
    catalog={r['asset_key'].split('/')[1]:r for r in json.loads((ROOT/'assets/model_catalog.json').read_text(encoding='utf8'))['models'] if r['asset_key'].startswith('Tonfa/')}
    summary={}
    for key,entry in catalog.items():
        if key in hand_index['pending']:continue
        prefix='weapon\\frontier_tf\\'+key
        slot=models.get(key)
        if slot:
            rel=Path(f'romfs/nativeNX/arc/weapon/w11/{slot:03}.arc')
            require(slot not in used and not any((base/rel).exists() for base in [game/'data',*overlay.iterdir()]),f'Occupied model {slot}')
            basename=f'weapon\\w11\\sou{slot:03}\\sou_'
        def hand(side):
            return basename+side+f'{slot:03}' if slot else prefix+'_'+side
        family=families.get(entry['source_model_id'])
        if family:
            src=kit/f'romfs/nativeNX/arc/weapon/w06/{family:03}.arc'
            contents=read_arc(src.read_bytes())
            rename={}
            for n,t,b in contents:
                leaf=n.rsplit('\\',1)[-1]
                if t in (MOD,MRL):
                    side=re.fullmatch(r'ton_([rl])\d+',leaf)
                    require(side is not None,'Unrecognized kit hand')
                    rename[n]=hand(side[1])
                elif t==TEX:rename[n]=prefix+'_'+leaf
            assets=[(rename[n],t,bind_material_paths(b,rename) if t==MRL else b) for n,t,b in contents]
        else:
            native=(ROOT/entry['glb']).parent/'native'
            bitmap=np.asarray(Image.open(next(native.glob('*.png'))).convert('RGBA'))
            old='weapon\\frontier\\tonfa\\wk007'
            rename={old+'_BM000':prefix+'_BM',old+'_spec':prefix+'_spec'}
            assets=[(prefix+'_BM',TEX,tex.encode_gu(bitmap,'rgba8'))]
            assets+= [(prefix+'_spec',TEX,b) for n,t,b in template if n==old+'_spec']
            for part,side in zip(hand_index['staged'][key],('r','l'),strict=True):
                data=bytearray((stage/key/part['file']).read_bytes())
                require(sha(data)==part['sha256'],'Staged model changed')
                info=mod.parse(data);require(info['material_names']==[key],'Unexpected staged material')
                at=info['offsets']['materials'];data[at:at+128]=b'fz_mat_000'.ljust(128,b'\0')
                mrl=next(b for n,t,b in template if t==MRL and n.endswith('sou_'+side+'004'))
                assets.extend([(hand(side),MRL,bind_material_paths(mrl,rename)),(hand(side),MOD,bytes(data))])
        validate_asset(assets)
        require(sum(t==MOD for n,t,b in assets)==2,'Missing hand')
        packed=arcpack.build(assets,level=3)
        require(read_arc(packed)==assets,'Archive verification failed')
        target=(out/'mod'/rel if slot else out/'mod/romfs/nativeNX/arc/frontier/tonfa'/(key+'.arc'))
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(packed)
        summary[key]={'archive':target.relative_to(out).as_posix(),'sha256':sha(packed),'slot':slot}
    (out/'models.json').write_text(json.dumps(summary,indent=2)+'\n')
    roster=json.loads((ROOT/'generated/frontier_tonfa_roster.json').read_text(encoding='utf8'))
    reachable={k:(v[0],1) for k,v in FORGES.items()}
    for r in roster:
        if r['id'] in FORGES:
            for child in r['next']:
                if rows[child]['upgrade']['verified']:
                    reachable[child]=(FORGES[r['id']][0],2)
    with (ROOT/'assets/combat/reference/rain_data/weapon_equipment.csv').open(encoding='utf-8-sig') as f:
        source={f"{int(r['id']):04X}":r for r in csv.DictReader(f) if r['weapon_class']=='11'}
        attributes={key:{k:int(row[k]) for k in ('element_id','element_raw','ailment_id','ailment_raw')}
                    for key,row in source.items()}
    registry={}
    for r in roster:
        key=r['id']
        recipe=rows[key]
        registry[key]=dict(name=r['name'], attributes=attributes[key], model=r['model'], archive=Path(summary[r['model']]['archive']).relative_to('mod').as_posix(),
                           equipment=reachable.get(key), forge=recipe['forge'], upgrade=recipe['upgrade'],
                           branches=r['next'])
    attach_upgrade_tree(registry, roster, source, rows)
    (out/'mod/frontier-tonfa.json').write_text(json.dumps(registry,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(len(summary),'material-bound pairs;',len(models),'native model slots')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('game','overlay','stage','kit','out'):p.add_argument(k,type=Path)
    a=p.parse_args();build(a.game,a.overlay,a.stage,a.kit,a.out)



