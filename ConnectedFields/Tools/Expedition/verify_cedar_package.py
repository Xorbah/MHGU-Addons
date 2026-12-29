"""Check Cedar against Hazel, including both prior launcher and field files."""
import argparse
from hashlib import sha256
import re
import json
import cedar_trails

from build_cedar_view import HEADERS, SOURCES, FOLDER, module
import verify_hazel_package as hazel
from verify_hazel_package import BASE, HERE, LAUNCH, PINS, load, normalized, file_hash, require

HAZEL = BASE/'Hazel/Installed.json'
INSTALLED = BASE/'Cedar/Installed.json'


SCENERY = {'day': ('7b19b824d4d309505c90fa8fff2d7f6c678df590b67c41e6e912d5ca939b08d5', '4f5584ce31d8cfdbe2571c6cba218aea0b9f9facae40f12f8ec4c1261fc760f2'),
           'night': ('1d9e52faa0dc1c8cb6fb512efca120e5a25c9f497c7857f9dd19ba38912696c1', '9bd42595e3fcbb02f2e46a694ed6efe47112a79eccfe466bfcd8e7dc17aa9dce'),
           'sync': ('19f3d4bdf3062f1f7296b7dc0cdee1e0c737414be0c467488de0de916ef42931', '2ea41432876137e4973daac826e0f71ba08274bbb5a17c91929ca7646de9d317')}
def validate(builds,old,here):
    require(set(builds)==set(old)==set(PINS),'Missing variant')
    for key,before in old.items():
        item=builds[key]
        stage,digest=SCENERY[key]
        shape={k:item.get(k) for k in ('changed','sight')}
        require(sha256(json.dumps(shape,sort_keys=True,allow_nan=False).encode()).hexdigest()==digest,
                'Different scenery measurement or altered room')
        prev=before['module']
        mod=item['module']
        require(before['folder']=='thicket-field-'+key and before['stage']==cedar_trails.PINS[key]
                and item==dict(before,source=before['stage'],folder='cedar-field-'+key,stage=stage,
                               module=mod,**shape),'Unexpected field, survey or quest change')
        if key!='sync':
            require(mod==prev,'Changed solo module '+key)
            continue
        require(prev['folder']=='hazel-paired-sync' and
                mod==dict(prev,folder=FOLDER,dll=mod['dll'],original=prev['dll'],source=SOURCES,
                          headers={k:file_hash(here/k) for k in HEADERS}) and
                re.fullmatch('[0-9a-f]{64}',mod['dll']) and mod['dll']!=prev['dll'],
                'Unexpected paired module or policy header')


def checked(key):
    require(__debug__,'Enable assertions')
    original=hazel.checked(key)
    require(original==load(HAZEL)['builds'][key], 'Different Hazel build')
    item=cedar_trails.build(key)
    require(item['module']==original['module'] and item['stage']==SCENERY[key][0],
            'Different source module or scenery')
    if key=='sync':
        item['module']=module(key)
    return item


def replacement(source,builds,*,reverse=False):
    mod=builds['sync']['module']
    require(mod['folder']==FOLDER and mod['dll']!=mod['original'] and
            all(re.fullmatch('[0-9a-f]{64}',mod[k]) for k in ('original','dll')),
            'Invalid Cedar module')
    edits=[(b'hazel-paired-sync',FOLDER.encode()),
           (mod['original'].upper().encode(),mod['dll'].upper().encode()),
           (b'thicket-field-$variant',b'cedar-field-$variant')]
    for k in SCENERY:
        item=builds[k]
        require(item['source']==cedar_trails.PINS[k] and item['stage']==SCENERY[k][0]
                and item['folder']=='cedar-field-'+k,'Unverified scenery selection')
        edits.append((item['source'].upper().encode(),item['stage'].upper().encode()))
    for old,new in edits:
        if reverse:
            old,new=new,old
        require(source.count(old)==1 and new not in source,'Unknown or repeated launcher selection')
        source=source.replace(old,new)
    return source


def verified_hazel(builds,*,base=BASE,launch=LAUNCH):
    before=load(base/'Hazel/Installed.json')
    validate(builds,before['builds'],launch.parent/'Expedition')
    source=launch.read_bytes()
    record=base/'Cedar/Installed.json'
    snapshot=base/'Cedar/PreviousLauncher.ps1.txt'
    successor=base/'Elm/Installed.json'
    if successor.exists():
        from verify_elm_package import verified_cedar
        require(record.is_file(),'Missing Cedar installation record')
        active,source=verified_cedar(load(successor)['builds'],base=base,launch=launch)
        require(active,'Missing Elm verification')
    installed=record.exists()
    if installed:
        require(load(record)==dict(previous=before['launcher'],builds=normalized(builds),
                                     launcher=sha256(source).hexdigest()),
                'Cedar manifest or launcher changed')
        prior=replacement(source,builds,reverse=True)
        require(replacement(prior,builds)==source,'Unexpected launcher edit')
    else:
        prior=source
        require(replacement(replacement(source,builds),builds,reverse=True)==prior,
                'Cannot undo launch selection')
    require(sha256(prior).hexdigest()==before['launcher'],'Changed Hazel launcher')
    require(not snapshot.exists() or snapshot.read_bytes()==prior,'Changed Hazel backup')
    return installed,prior


def verify_launch(builds,*,base=BASE,launch=LAUNCH):
    installed,_=verified_hazel(builds,base=base,launch=launch)
    require(hazel.verify_launch(load(base/'Hazel/Installed.json')['builds'],base=base,launch=launch),
            'Missing verified Hazel installation')
    return installed


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--variant',choices=[*PINS,'all'],default='all')
    args=cli.parse_args()
    builds={}
    for k in (PINS if args.variant=='all' else [args.variant]):
        item=builds[k]=checked(k)
        print(k,item['stage'],item['module']['dll'],flush=True)
    if args.variant=='all':
        print('Verified installed Cedar.' if verify_launch(builds) else 'Verified Cedar candidate.')
