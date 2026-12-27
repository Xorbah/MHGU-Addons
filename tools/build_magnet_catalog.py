"""Bind Frontier class-13 records to existing GU Magnet Spike model slots and audit recipes."""
from weapon_upgrade_tree import attach_upgrade_tree
import argparse
import csv
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np
from frontier_attributes import write_rules
from bind_gu import ROOT, read_arc, read_table, require, sha, validate_asset, fmod2gu, mod
from import_tonfa_recipes import build as match_recipes

# Original beta.7.5 can resolve only family IDs 0..136 and level indices 0..958.
FIRST_FAMILY, FIRST_LEVEL = 137, 4096

def gu_sharpness(profiles, bar):
    widths=dict((k,int(n)) for k,n in re.findall(r'class="([roygbwps]) s(\d+)"',bar))
    colors=np.array([widths.get(k,0) for k in 'roygbwp'])
    colors[-1]+=widths.get('s',0)
    require(colors.sum()>0,'Missing sharpness bar')
    # Ferias widths are percentages of the display bar. GU clips
    # its cumulative profile at 150 + 25*step, with even steps 0..12.
    target=colors.cumsum()*4.5
    steps=np.arange(0,13,2)
    drawn=np.minimum(profiles[:,None,:],150+25*steps[None,:,None])
    highest=int(np.flatnonzero(colors)[-1])
    highest_gu=np.zeros(drawn.shape[:2],dtype=int)
    for color in range(7):
        highest_gu=np.where(np.diff(drawn,axis=2,prepend=0)[:,:,color]>0,color,highest_gu)
    loss=np.square(drawn-target).sum(axis=2)+np.abs(highest_gu-highest)*1e7
    profile,step=np.unravel_index(np.argmin(loss),loss.shape)
    return int(profile),int(steps[step])

def build(game, overlay, pages, out):
    roster=json.loads((ROOT/'generated/frontier_magspike_roster.json').read_text(encoding='utf8'))
    sys.path.insert(0,str(ROOT.parent/'upstream/definitive-edition/tools'))
    import portdata
    extra=[]
    for file in (overlay/'MHGU Definitive Edition/romfs/nativeNX/mhgu_de').glob('*.bin'):
        if file.read_bytes()[:4]!=b'MH4P':continue
        hdr,sections=portdata.read(file)
        for tag,payload in sections:
            if tag=='ITEM':
                items=portdata.decode(tag,payload,portdata.nlangs(hdr))
                extra.extend((r[0],names[0]) for r,names in zip(items['items'],items['text'][0],strict=True))
    recipes=match_recipes(game,pages,'magspike',extra)
    require(not any(v[k]['verified'] for v in recipes.values() for k in ('forge','upgrade')),
            'A recipe now resolves. Add its native forge or upgrade row before rebuilding.')
    models=[m for m in json.loads((ROOT/'assets/model_catalog.json').read_text(encoding='utf8'))['models']
            if m['asset_key'].startswith('Magnet_Spike/')]
    installed={}
    for slot in range(1,41):
        relative=f'romfs/nativeNX/arc/weapon/w05/{slot:03}.arc'
        archive=(overlay/'MHGU Definitive Edition'/relative).read_bytes()
        parts=read_arc(archive);validate_asset(parts)
        n,_,mesh=next(p for p in parts if p[1]==0x58a15856)
        material,=mod.parse(mesh)['material_names']
        textures={a:b for a,t,b in parts if t==0x241f5deb}
        key=(sha(mesh),sha(textures[n+'_BM']),sha(textures[n+'_BM+A']))
        require(key not in installed,'Ambiguous installed model')
        installed[key]=(slot,relative,sha(archive),material)
    material,={v[3] for v in installed.values()}
    assets={}
    for m in models:
        folder=(ROOT/m['glb']).parent/'native'
        mesh=fmod2gu.build_mod(next(folder.glob('*.fmod')).read_bytes(),next(folder.glob('*.fskl')).read_bytes(),material)
        bm,alpha=fmod2gu.gu_textures(next(folder.glob('*.png')).read_bytes())
        slot,path,digest,_=installed[(sha(mesh),sha(bm),sha(alpha))]
        assets[folder.parent.name]=dict(slot=slot,archive=path,sha256=digest)
    assert len(set(x['slot'] for x in assets.values()))==len(models)==40
    file=ROOT/'assets/combat/reference/rain_data/weapon_equipment.csv'
    with file.open(encoding='utf-8-sig') as f:
        stats={f"{int(r['id']):04X}":r for r in csv.DictReader(f) if r['weapon_class']=='13'}
    with file.open(encoding='utf-8-sig') as f:
        write_rules(ROOT/'module',{(int(r['element_id']),int(r['ailment_id'])) for r in csv.DictReader(f)
                                  if r['weapon_class'] in ('11','13')})
    entries={r['id']:r for r in roster}
    assert recipes.keys()==entries.keys()==stats.keys()
    tables={n:v for n,t,v in read_arc((game/'data/romfs/nativeNX/loc/arc/resident.arc').read_bytes())}
    profiles=np.asarray([struct.unpack('<7H',r) for r in read_table(tables[r'table\kireajiData'],14)])
    # Choose a native sharpness profile by its seven color boundaries; GU caps at purple.
    sharp={}
    evolution={}
    for page in ('magspike','magspike_s'):
        src=(pages/(page+'.htm')).read_text(encoding='utf8')
        for key,suffix,bar in re.findall(r'<td id="l([A-F0-9]{4})(\d*)"[^\n]*?<ul[^>]*>(.*?)</ul>',src):
            sharp[key,int(suffix or 1)]=gu_sharpness(profiles,bar)
        if page=='magspike_s':
            for key,suffix,body in re.findall(r'<td id="l([A-F0-9]{4})(\d*)"[^>]*>(.*?)</tr>',src,re.S):
                cells=re.findall(r'<td[^>]*>(.*?)</td>',body,re.S)
                lv=int(suffix or 1)
                require(f'<b>Lv{lv}</b>' in body,'Evolution level label differs')
                parts=cells[1].split('<br>')
                attack,affinity=map(int,re.fullmatch(r'(\d+) (-?\d+)%',parts[0]).groups())
                attrs=dict(line.rsplit(' ',1) for line in parts[1:])
                raw=(attack*10+27)//54
                element=sum(int(amount)//10 for attr,amount in attrs.items() if attr in ('Fire','Water','Thunder','Dragon','Ice'))
                status=int(attrs.get('\u6bd2',0))//10
                require(len(attrs)==sum(attr in ('Fire','Water','Thunder','Dragon','Ice','\u6bd2') for attr in attrs),'Unrecognized Evolution attribute')
                row=(raw,affinity,element,status,int(cells[3]))
                seq=evolution.setdefault(key,[])
                require(lv==len(seq)+1,'Evolution level missing or duplicated')
                seq.append(row)
    # Each linear segment is one GU equipment family. A source branch or a
    # different model/element starts a new family. No acquisition edges are installed.
    children={k:sorted(set(v['next'])) for k,v in entries.items()}
    parent={k:[] for k in entries}
    for k,edges in children.items():
        for child in edges:parent[child].append(k)
    def compatible(k,c):
        return (len(children[k])==len(parent[c])==1 and entries[k]['model']==entries[c]['model']
                and all(stats[k][f]==stats[c][f] for f in ('element_id','ailment_id')))
    require(len(evolution)==40 and all(len(seq)==100 for seq in evolution.values()),"Incomplete Evolution catalog")
    chains=[]
    for key in sorted(entries):
        if any(compatible(p,key) for p in parent[key]):continue
        chain=[key]
        while children[chain[-1]] and compatible(chain[-1],children[chain[-1]][0]):
            chain.append(children[chain[-1]][0])
        chains.append(chain)
    require(sorted(k for c in chains for k in c)==sorted(entries) and FIRST_FAMILY+len(chains)<=256,'Family layout overflow')
    header=['/* Generated from the pinned Frontier catalog. */','static const Family families[] = {']
    levels=[];names=[];powers=[];power_start=[];registry={};index=FIRST_LEVEL
    for family,chain in enumerate(chains,FIRST_FAMILY):
        key=chain[0];v=stats[key];elem=int(v['element_id']);ail=int(v['ailment_id'])
        # GU's single-element row supports standard elements or one standalone status.
        kind=5+ail if ail else elem if 1<=elem<=5 else 0
        count=sum(len(evolution.get(k,[None])) for k in chain)
        require(count==len(chain) or len(chain)==1,"Evolution family collision")
        header.append(f"    {{{index},{assets[entries[key]['model']]['slot']},{count},{kind},{min(9,int(v['rarity_raw']))},{len(names)},{elem},{ail}}},")
        power_start.append(f"    {len(powers)},")
        for lv,k in enumerate(chain,1):
            r=stats[k];e=entries[k];name=e['name'].replace('・',' ').replace('α','Alpha').replace('β','Beta')
            seq=evolution.get(k,[(int(r['true_raw']),int(r['affinity']),int(r['element_raw']),int(r['ailment_raw']),int(r['slots']))])
            ordinal=len(names);names.append(json.dumps(name,ensure_ascii=False))
            for rank,(raw,affinity,element,status,slots) in enumerate(seq,1):
                level=rank if k in evolution else lv
                value=(status if ail else element) if kind else 0
                profile,length=sharp[k,rank]
                fields=(0,index+rank-1,family,(level-1)%32+1,profile,length,raw,0,affinity,value,slots,0)
                levels.append('    {'+','.join(map(str,fields))+'},')
                require(ordinal<=255 and 0<=element<=255 and (count==100)==(len(seq)==100), "Unexpected Magnet Spike layout")
                if elem>5 or (elem and ail): powers.append(f'    {element},')
            registry[k]=dict(name=e['name'],displayName=name,family=family,level=lv,index=index,model=e['model'],
                 page=e['page'],numericLevels=e['levels'],next=children[k],sourceStats=r,
                 forge=recipes[k]['forge'],upgrade=recipes[k]['upgrade'],craftable=False)
            if k in evolution:
                registry[k]['evolutionRanks']=[
                    dict(rank=n,saveFamily=family+((n-1)//32)*256,saveLevel=(n-1)%32+1,
                         attack=row[0],affinity=row[1],element=row[2],ailment=row[3],slots=row[4],
                         sharpness=sharp[k,n])
                    for n,row in enumerate(seq,1)]
            index+=len(seq)
    attach_upgrade_tree(registry, roster, stats, recipes)
    header+=['};','static Level levels[] = {',*levels,'};','static const char *const names[] = {',* [n+',' for n in names],'};','static const uint16_t power_start[] = {',*power_start,'};','static const uint8_t powers[] = {',*powers,'};']
    (ROOT/'module/magnet_catalog.inc').write_text('\n'.join(header)+'\n',encoding='utf8')
    out.mkdir(exist_ok=True,parents=True)
    (out/'frontier-magnet-spike.json').write_text(json.dumps(dict(models=assets,equipment=registry),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    bindings={k:[v['family'],v['level'],v['index'],assets[v['model']]['slot']] for k,v in registry.items()}
    (ROOT/'generated/frontier_magspike_bindings.json').write_text(json.dumps(bindings,indent=2)+'\n')
    print(len(chains),'native families;',len(registry),'named records;',len(assets),'verified archives')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('game','overlay','pages','output'):parser.add_argument(name,type=Path)
    a=parser.parse_args();build(a.game,a.overlay,a.pages,a.output)

