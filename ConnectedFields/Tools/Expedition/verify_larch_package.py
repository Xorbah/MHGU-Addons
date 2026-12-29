"""Verify the paired Larch HUD and the unchanged Thicket stages.

No flags are required for a read-only check. The reports reuse the earlier
camera and floor measurements only after the stage archives, collision and
all supporting files have passed their Thicket hashes again.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import verify_thicket_package as thicket
from build_larch_view import HEADERS, SOURCES, module
from fern_paths import archive
from sylvan_ground import MAP, require
from thicket_trails import HERE, BASE, PINS, file_hash
from verify_thicket_package import LAUNCH, load, normalized


OUT = BASE/'Larch'
INSTALLED = OUT/'Installed.json'
THICKET = BASE/'Thicket/Installed.json'
LARCH_VIEW = thicket.THICKET_VIEW.replace('thicket-view-sync', 'larch-paired-sync')


def validate_report(k, item, old, *, here=HERE):
    require(k in PINS and item['variant']==k, 'Unexpected Larch variant')
    if k!='sync':
        require(item==old, 'Changed solo build for '+k)
        return
    require(set(item)==set(old) and all(item[n]==old[n] for n in old if n!='module'),
            'Larch must reuse the complete Thicket field and camera surveys')
    original = old['module']
    actual = item['module']
    require(original['folder']=='thicket-view-sync' and set(actual)==set(original) and
            actual['folder']=='larch-paired-sync' and actual['source']==SOURCES and
            actual['headers']=={name:file_hash(here/name) for name in HEADERS} and
            actual['original']==original['dll'] and actual['dll']!=original['dll'] and
            re.fullmatch('[0-9a-f]{64}',actual['dll']) and
            all(actual[n]==original[n] for n in ('stream','extension')),
            'Unexpected Larch paired observer, camera or texture stream')


def checked(k):
    """Verify the on-disk source and output module, plus every stage file."""
    from field import ROOT
    require(__debug__, 'Enable Python assertions')
    old = load(THICKET)['builds'][k]
    thicket.validate_report(k,old,load(thicket.MEADOW)['builds'][k],file_hash(BASE/'Routes.json'))
    folder = ROOT/old['folder']
    expected = dict(old['unmodified'])
    expected[archive(k).as_posix()] = old['stage']
    expected[MAP.as_posix()] = old['ground']['sha256']
    actual = {p.relative_to(folder).as_posix():file_hash(p)
              for p in (folder/'mods').rglob('*') if p.is_file()}
    require(actual==expected, 'Changed Thicket stage, floor or other files for '+k)
    item = dict(old,module=module(k))
    validate_report(k,item,old)
    return item


def replacement(source, builds, *, reverse=False):
    """Only change the paired module directory and the paired DLL pin."""
    require(set(builds)==set(PINS),'Missing variant')
    mod = builds['sync']['module']
    require(mod['folder']=='larch-paired-sync' and mod['dll']!=mod['original'] and
            all(re.fullmatch('[0-9a-f]{64}',mod[n]) for n in ('dll','original')),
            'Invalid Larch module identity')
    for l,r in ((thicket.THICKET_VIEW,LARCH_VIEW),(mod['original'].upper(),mod['dll'].upper())):
        old,new = (r,l) if reverse else (l,r)
        require(source.count(old.encode())==1 and new.encode() not in source,
                'Unexpected existing launcher selection or pin')
        source = source.replace(old.encode(),new.encode())
    tag = b'thicket-view-sync' if reverse else b'larch-paired-sync'
    absent = b'larch-paired-sync' if reverse else b'thicket-view-sync'
    require(source.count(tag)==1 and absent not in source,'Ambiguous paired HUD selection')
    if not reverse:
        thicket._pins(source.replace(LARCH_VIEW.encode(),thicket.THICKET_VIEW.encode()),
                      builds,'thicket')
    return source


def verified_thicket(builds, *, base=BASE, launch=LAUNCH):
    """Return installation status and the original launcher for prior checks."""
    old = load(base/'Thicket/Installed.json')
    require(set(builds)==set(old['builds'])==set(PINS),'Expected all three Larch variants')
    for k in PINS:
        validate_report(k,builds[k],old['builds'][k],here=launch.parent/'Expedition')
    source = launch.read_bytes()
    record = base/'Larch/Installed.json'
    snapshot = base/'Larch/PreviousLauncher.ps1.txt'
    successor = base/'Alder/Installed.json'
    if successor.exists():
        from verify_alder_package import verified_larch
        require(record.is_file(),'Missing Larch installation record')
        active,source = verified_larch(load(successor)['builds'],base=base,launch=launch)
        require(active,'Missing Alder verification')
    if record.exists():
        installed = load(record)
        require(installed==dict(previous=old['launcher'],builds=normalized(builds),
                                launcher=sha256(source).hexdigest()),
                'Larch manifest does not match the verified builds and launcher')
        prior = replacement(source,builds,reverse=True)
        require(source==replacement(prior,builds),'Unexpected change in paired launcher')
    else:
        prior = source
        require(replacement(replacement(source,builds),builds,reverse=True)==source,
                'Irreversible Larch edit')
    if snapshot.exists():
        require(snapshot.read_bytes()==prior,'Previous Thicket launcher differs')
    require(sha256(prior).hexdigest()==old['launcher'],'Changed Thicket launcher')
    return record.exists(),prior


def verify_launch(builds, *, base=BASE, launch=LAUNCH):
    current,_ = verified_thicket(builds,base=base,launch=launch)
    old = load(base/'Thicket/Installed.json')
    require(thicket.verify_launch(old['builds'],base=base,launch=launch),
            'Missing verified Thicket predecessor')
    return current


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--variant',choices=[*PINS,'all'],default='all')
    cli.add_argument('--reports',type=Path,help='Save new verified-<variant>.json reports')
    args = cli.parse_args()
    builds = {}
    for k in PINS if args.variant=='all' else [args.variant]:
        item = builds[k] = checked(k)
        if args.reports:
            args.reports.mkdir(exist_ok=True,parents=True)
            with (args.reports/f'verified-{k}.json').open('x',encoding='utf-8') as f:
                json.dump(item,f,indent=2,allow_nan=False)
        print(k,item['stage'],item['module']['dll'],flush=True)
    if args.variant=='all':
        installed = verify_launch(builds)
        print('Verified installed Larch.' if installed else
              'Verified Larch candidates. Thicket remains active.')


if __name__=='__main__':
    main()
