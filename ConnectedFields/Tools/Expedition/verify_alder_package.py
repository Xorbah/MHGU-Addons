"""Check Alder against Larch, including both prior launcher and field files."""
import argparse
from hashlib import sha256
import re

from build_alder_view import HEADERS, SOURCES, FOLDER, module
import verify_larch_package as larch
from verify_larch_package import BASE, HERE, LAUNCH, PINS, load, normalized, file_hash, require

LARCH = BASE/'Larch/Installed.json'
INSTALLED = BASE/'Alder/Installed.json'


def validate(builds,old,here):
    require(set(builds)==set(old)==set(PINS),'Missing variant')
    for key,before in old.items():
        item = builds[key]
        if key!='sync':
            require(item==before,'Changed solo variant '+key)
            continue
        prev = before['module']
        mod = item['module']
        require(item==dict(before,module=mod) and prev['folder']=='larch-paired-sync' and
                mod==dict(prev,folder=FOLDER,dll=mod['dll'],original=prev['dll'],source=SOURCES,
                          headers={k:file_hash(here/k) for k in HEADERS}) and
                re.fullmatch('[0-9a-f]{64}',mod['dll']) and mod['dll']!=prev['dll'],
                'Unexpected paired module, policy header or field change')


def checked(key):
    require(__debug__,'Enable assertions')
    original=larch.checked(key)
    require(original==load(LARCH)['builds'][key], 'Different Larch build')
    return dict(original,module=module(key)) if key=='sync' else original


def replacement(source,builds,*,reverse=False):
    mod=builds['sync']['module']
    require(mod['folder']==FOLDER and mod['dll']!=mod['original'] and
            all(re.fullmatch('[0-9a-f]{64}',mod[k]) for k in ('original','dll')),
            'Invalid Alder module')
    for old,new in [(b'larch-paired-sync',FOLDER.encode()),
                    (mod['original'].upper().encode(),mod['dll'].upper().encode())]:
        if reverse:
            old,new=new,old
        require(source.count(old)==1 and new not in source,'Unknown or repeated paired selection')
        source=source.replace(old,new)
    return source


def verified_larch(builds,*,base=BASE,launch=LAUNCH):
    before=load(base/'Larch/Installed.json')
    validate(builds,before['builds'],launch.parent/'Expedition')
    source=launch.read_bytes()
    record=base/'Alder/Installed.json'
    snapshot=base/'Alder/PreviousLauncher.ps1.txt'
    successor=base/'Birch/Installed.json'
    if successor.exists():
        from verify_birch_package import verified_alder
        require(record.is_file(),'Missing Alder installation record')
        active,source=verified_alder(load(successor)['builds'],base=base,launch=launch)
        require(active,'Missing Birch verification')
    installed=record.exists()
    if installed:
        require(load(record)==dict(previous=before['launcher'],builds=normalized(builds),
                                     launcher=sha256(source).hexdigest()),
                'Alder manifest or launcher changed')
        prior=replacement(source,builds,reverse=True)
        require(replacement(prior,builds)==source,'Unexpected launcher edit')
    else:
        prior=source
        require(replacement(replacement(source,builds),builds,reverse=True)==prior,
                'Cannot undo launch selection')
    require(sha256(prior).hexdigest()==before['launcher'],'Changed Larch launcher')
    require(not snapshot.exists() or snapshot.read_bytes()==prior,'Changed Larch backup')
    return installed,prior


def verify_launch(builds,*,base=BASE,launch=LAUNCH):
    installed,_=verified_larch(builds,base=base,launch=launch)
    require(larch.verify_launch(load(base/'Larch/Installed.json')['builds'],base=base,launch=launch),
            'Missing verified Larch installation')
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
        print('Verified installed Alder.' if verify_launch(builds) else 'Verified Alder candidate.')
