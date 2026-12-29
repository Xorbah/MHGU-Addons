"""Verify the three Thicket candidates or the installed Thicket launch pins.

Run without options for a read-only check. Use --reports to keep the verified
measurements for each variant.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from build_thicket_view import HEADERS, SOURCES
from fern_paths import archive
from thicket_trails import HERE, BASE, PINS, build, file_hash
from sylvan_ground import require


OUT = BASE/'Thicket'
LAUNCH = HERE.parent/'Start-Field.ps1'
PRIOR = OUT/'PreviousLauncher.ps1.txt'
INSTALLED = OUT/'Installed.json'
MEADOW = BASE/'Meadow/Installed.json'
PRIOR_VIEW = r'$modules = Join-Path $lab "verdant-view-$variant\engine_modules"'
THICKET_VIEW = (r"$modules = if ($variant -eq 'sync') { Join-Path $lab 'thicket-view-sync\engine_modules' } "
                r'else { Join-Path $lab "verdant-view-$variant\engine_modules" }')


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def normalized(data):
    return json.loads(json.dumps(data, allow_nan=False))


def validate_report(k, item, old, route_hash):
    """Check measurements against the corresponding Meadow baseline."""
    require(k in PINS and item['variant']==k and item['folder']=='thicket-field-'+k,
            'Unexpected candidate variant or folder')
    require(item['source']==old['stage']==PINS[k] and item['stage']!=PINS[k]
            and re.fullmatch('[a-f0-9]{64}', item['stage']), 'Incorrect scenery identity')
    for name in ('ground','unmodified','entries'):
        require(item[name]==old[name], f'{k} changed Meadow {name}')
    module,baseline=item['module'],old['module']
    if k=='sync':
        require(module['folder']=='thicket-view-sync' and module['source']==SOURCES
                and module['original']==baseline['dll'] and module['dll']!=baseline['dll']
                and re.fullmatch('[a-f0-9]{64}',module['dll'])
                and module['headers']=={name:file_hash(HERE/name) for name in HEADERS}
                and all(module[n]==baseline[n] for n in ('stream','extension')),
                'Unexpected paired module, stream or camera')
    else:
        require(module==baseline and module['folder']=='verdant-view-'+k,
                f'{k} must retain the Meadow module')
    light = 'd' if k=='day' else 'n'
    expected = f'stage\\m01{light}\\m01a06{light}\\m01a06{light}'
    require(item['changed']==[expected], 'Expected only the Area 6 visual model')
    turf = item['turf']
    require(turf['variant']==k and turf['material']=='grd01_BM'
            and turf['samples']==2 and turf['draws']==1
            and turf['vertices']==2*old['turf']['vertices']==3594
            and turf['faces']==2*old['turf']['faces']==6820 and turf['added_bytes']==70408
            and turf['sample_spacing_texels']==[1.25,1.25]
            and .48<turf['before_rms_texels']<.49 and 0.<turf['after_rms_texels']<.047,
            'Unexpected Area 6 grass coverage or sampling')
    require(item['grade']==old['grade'] and item['grade']['archive']==item['ground']['sha256'],
            'Western gate floor survey changed')
    seams = item['seams']
    require(seams['scale']==4 and set(seams['views'])==set(old['seams']['views']),
            'Incomplete seam survey')
    for name,view in seams['views'].items():
        require(view['samples']==old['seams']['views'][name]['samples']
                and view['misses']==0 and 0<=view['max_step']<14, f'Uncovered bank at {name}')
    replay = item['measured']
    require(replay['stage']==item['stage'] and replay['poses']==26 and replay['blocked']==[],
            'Recorded camera mismatch')
    boom = item['boom']
    require(boom['variant']==k and boom['archive_sha256']==item['stage']
            and boom['routes_sha256']==route_hash==old['boom']['routes_sha256'],
            'Camera survey archive or routes changed')
    def clear(result, total):
        return result['poses']==total and all(result[n]==0 for n in ('solid_axis','solid_near','solid_poses'))
    require(boom['normal']['changed']==0 and clear(boom['normal'],45774),
            'Ordinary follow camera changed or blocked')
    require(clear(boom['low']['after'],15258) and boom['low']['remaining']==[],
            'Low camera obstruction')
    camp = boom['camp']['after']
    require(camp['poses']==172 and not (camp['volume'] or camp['center'] or camp['contacts']),
            'Camp clearance failure')
    require(set(boom['measured'])=={'VerdantLevel','VerdantZoom'} and
            all(clear(v['modeled'],6) and len(v['views'])==6 for v in boom['measured'].values()),
            'Measured camera replay incomplete or blocked')


def checked(k):
    """Rebuild in memory and independently read the packed floor and camera."""
    from field import ROOT
    from verify_canopy_views import check as replay
    from verify_verdant_boom import check as camera
    from verify_sylvan_grade import edges, floor_check
    require(__debug__, 'Run with Python assertions enabled')
    result = build(k)
    folder = ROOT/result['folder']
    path = folder/archive(k)
    # The old sloped edge and the added floor face are measured against
    # Verdant. Meadow already contains the repair and cannot be its own baseline.
    result['grade'] = floor_check(folder, ROOT/('verdant-stage-'+k))
    result['seams'] = edges(path,k)
    result['measured'] = replay(k,stage=path)
    result['boom'] = camera(k,path)
    validate_report(k,result,load(MEADOW)['builds'][k],file_hash(BASE/'Routes.json'))
    return result


def _pins(data, builds, generation):
    view=THICKET_VIEW if generation=='thicket' else PRIOR_VIEW
    require(data.count(view.encode())==1 and
            data.count(b'thicket-view-sync')==int(generation=='thicket'),
            'Unexpected camera selection for sync or solo play')
    require(data.count((generation+'-field-$variant').encode())==1
            and data.count(b'verdant-view-$variant')==1,'Wrong field or camera folder')
    require(set(builds)==set(PINS),'Expected three build records')
    for k,item in builds.items():
        for name,pin in [('scenery',item['stage']),('view',item['module']['dll'])]:
            field = f"{k} = '{pin.upper()}'".encode()
            require(data.count(field)==1 and data.count(pin.upper().encode())==1,
                    f'Incorrect {k} {name} pin')
    floors = {b['ground']['sha256'] for b in builds.values()}
    require(len(floors)==1 and data.count(floors.pop().upper().encode())==1,'Incorrect shared floor pin')


def replacement(source, builds, *, reverse=False):
    """Prepare exact reversible byte edits, preserving both launcher layouts."""
    require(set(builds)==set(PINS) and len({r['stage'] for r in builds.values()})==3,
            'Expected distinct day, night and sync stages')
    sync = builds['sync']['module']
    require(sync['folder']=='thicket-view-sync' and sync['dll']!=sync['original']
            and all(re.fullmatch('[a-f0-9]{64}',sync[n]) for n in ('dll','original')),
            'Invalid paired module identity')
    edits = [('Meadow blends the western Area 6 grass into the trail on the Sylvan floor.',
              'Thicket softens Area 6 grass and updates the paired night trial.'),
             ('meadow-field-$variant','thicket-field-$variant'),
             (PRIOR_VIEW,THICKET_VIEW),
             (sync['original'].upper(),sync['dll'].upper())]
    for k,item in builds.items():
        require(item['variant']==k and item['folder']=='thicket-field-'+k and item['source']==PINS[k],
                'Expected release stages derived from Meadow')
        require(re.fullmatch('[a-f0-9]{64}',item['stage']) and item['stage'] not in PINS.values(),
                'Invalid Thicket stage hash')
        edits.append((PINS[k].upper(),item['stage'].upper()))
    for left,right in edits:
        before,after = (right,left) if reverse else (left,right)
        require(source.count(before.encode())==1 and after.encode() not in source,
                'Unexpected launcher bytes for '+before)
        source = source.replace(before.encode(),after.encode())
    if not reverse:
        _pins(source,builds,'thicket')
    return source


def verified_meadow(builds, *, base=BASE, launch=LAUNCH):
    """Check the live launcher and, if installed, its exact Meadow predecessor."""
    old = load(base/'Meadow/Installed.json')
    route_hash = file_hash(base/'Routes.json')
    require(set(builds)==set(PINS),'Expected three Thicket surveys')
    for k,item in builds.items():
        validate_report(k,item,old['builds'][k],route_hash)
    source = launch.read_bytes()
    record = base/'Thicket/Installed.json'
    snapshot = base/'Thicket/PreviousLauncher.ps1.txt'
    successor = base/'Larch/Installed.json'
    if successor.exists():
        from verify_larch_package import verified_thicket
        require(record.is_file(), 'Larch requires the Thicket installation record')
        present,source = verified_thicket(load(successor)['builds'],base=base,launch=launch)
        require(present, 'Missing Larch launcher record')
    if record.exists():
        installed = load(record)
        require(installed['builds']==normalized(builds) and installed['previous']==old['launcher'],
                'Installed Thicket data differs from verification')
        require(sha256(source).hexdigest()==installed['launcher'], 'Thicket launcher changed')
        # A public checkout may omit the historical script. Reversing the
        # versioned edits must reproduce its independently recorded hash.
        prior = snapshot.read_bytes() if snapshot.exists() else replacement(source,builds,reverse=True)
        require(source==replacement(prior,builds), 'Unexpected Thicket launcher changes')
    else:
        prior = source
        if snapshot.exists():
            require(snapshot.read_bytes()==prior,'Stale Meadow snapshot')
        replacement(prior,builds)
    require(sha256(prior).hexdigest()==old['launcher'], 'Incorrect Meadow launcher identity')
    _pins(prior,old['builds'],'meadow')
    return record.exists(),prior


def verify_launch(builds, *, base=BASE, launch=LAUNCH):
    return verified_meadow(builds,base=base,launch=launch)[0]


def main():
    require(__debug__,'Run with Python assertions enabled')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--reports',type=Path,help='Write new verified-<variant>.json reports')
    cli.add_argument('--variant',choices=[*PINS,'all'],default='all')
    args = cli.parse_args()
    builds = {}
    for k in PINS if args.variant=='all' else [args.variant]:
        item = builds[k] = checked(k)
        if args.reports:
            args.reports.mkdir(exist_ok=True,parents=True)
            with (args.reports/f'verified-{k}.json').open('x',encoding='utf-8') as f:
                json.dump(item,f,allow_nan=False,indent=2)
        print(k,item['stage'],item['seams'],flush=True)
    if args.variant=='all':
        current = verify_launch(builds)
        if (BASE/'Larch/Installed.json').exists():
            print('Verified Thicket and the active Larch launcher.')
        else:
            print('Verified installed Thicket.' if current else 'Verified Thicket candidates. Meadow remains active.')


if __name__=='__main__':
    main()
