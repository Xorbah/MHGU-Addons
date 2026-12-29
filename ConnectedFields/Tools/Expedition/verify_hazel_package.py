"""Check Hazel against Birch, including both prior launcher and field files."""
import argparse
from hashlib import sha256
import re

from build_hazel_view import HEADERS, SOURCES, FOLDER, module
import verify_birch_package as birch
from verify_birch_package import BASE, HERE, LAUNCH, PINS, load, normalized, file_hash, require

BIRCH = BASE/'Birch/Installed.json'
INSTALLED = BASE/'Hazel/Installed.json'


def validate(builds,old,here):
    require(set(builds)==set(old)==set(PINS),'Missing variant')
    for key,before in old.items():
        item = builds[key]
        if key!='sync':
            require(item==before,'Changed solo variant '+key)
            continue
        prev = before['module']
        mod = item['module']
        require(item==dict(before,module=mod) and prev['folder']=='birch-paired-sync' and
                mod==dict(prev,folder=FOLDER,dll=mod['dll'],original=prev['dll'],source=SOURCES,
                          headers={k:file_hash(here/k) for k in HEADERS}) and
                re.fullmatch('[0-9a-f]{64}',mod['dll']) and mod['dll']!=prev['dll'],
                'Unexpected paired module, policy header or field change')


def checked(key):
    require(__debug__,'Enable assertions')
    original=birch.checked(key)
    require(original==load(BIRCH)['builds'][key], 'Different Birch build')
    return dict(original,module=module(key)) if key=='sync' else original


def replacement(source,builds,*,reverse=False):
    mod=builds['sync']['module']
    require(mod['folder']==FOLDER and mod['dll']!=mod['original'] and
            all(re.fullmatch('[0-9a-f]{64}',mod[k]) for k in ('original','dll')),
            'Invalid Hazel module')
    for old,new in [(b'birch-paired-sync',FOLDER.encode()),
                    (mod['original'].upper().encode(),mod['dll'].upper().encode())]:
        if reverse:
            old,new=new,old
        require(source.count(old)==1 and new not in source,'Unknown or repeated paired selection')
        source=source.replace(old,new)
    return source


def verified_birch(builds,*,base=BASE,launch=LAUNCH):
    before=load(base/'Birch/Installed.json')
    validate(builds,before['builds'],launch.parent/'Expedition')
    source=launch.read_bytes()
    record=base/'Hazel/Installed.json'
    snapshot=base/'Hazel/PreviousLauncher.ps1.txt'
    successor=base/'Cedar/Installed.json'
    if successor.exists():
        from verify_cedar_package import verified_hazel
        require(record.is_file(),'Missing Hazel installation record')
        active,source=verified_hazel(load(successor)['builds'],base=base,launch=launch)
        require(active,'Missing Cedar verification')
    installed=record.exists()
    if installed:
        require(load(record)==dict(previous=before['launcher'],builds=normalized(builds),
                                     launcher=sha256(source).hexdigest()),
                'Hazel manifest or launcher changed')
        prior=replacement(source,builds,reverse=True)
        require(replacement(prior,builds)==source,'Unexpected launcher edit')
    else:
        prior=source
        require(replacement(replacement(source,builds),builds,reverse=True)==prior,
                'Cannot undo launch selection')
    require(sha256(prior).hexdigest()==before['launcher'],'Changed Birch launcher')
    require(not snapshot.exists() or snapshot.read_bytes()==prior,'Changed Birch backup')
    return installed,prior


def verify_launch(builds,*,base=BASE,launch=LAUNCH):
    installed,_=verified_birch(builds,base=base,launch=launch)
    require(birch.verify_launch(load(base/'Birch/Installed.json')['builds'],base=base,launch=launch),
            'Missing verified Birch installation')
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
        print('Verified installed Hazel.' if verify_launch(builds) else 'Verified Hazel candidate.')
