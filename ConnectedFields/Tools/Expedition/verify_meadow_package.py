"""Verify the three Meadow candidates or the installed Meadow launch pins.

Run without options for a read-only check. Use --reports to keep the verified
measurements for each variant.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from fern_paths import archive
from meadow_trails import HERE, BASE, PINS, build, file_hash
from sylvan_ground import require


OUT = BASE/'Meadow'
LAUNCH = HERE.parent/'Start-Field.ps1'
PRIOR = OUT/'PreviousLauncher.ps1.txt'
INSTALLED = OUT/'Installed.json'
SYLVAN = BASE/'Sylvan/Installed.json'


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def normalized(data):
    return json.loads(json.dumps(data, allow_nan=False))


def validate_report(k, item, old, route_hash):
    """Check measurements against the corresponding Sylvan baseline."""
    require(k in PINS and item['variant']==k and item['folder']=='meadow-field-'+k,
            'Unexpected candidate variant or folder')
    require(item['source']==old['stage']==PINS[k] and item['stage']!=PINS[k]
            and re.fullmatch('[a-f0-9]{64}', item['stage']), 'Incorrect scenery identity')
    for name in ('ground','module','unmodified','entries'):
        require(item[name]==old[name], f'{k} changed Sylvan {name}')
    light = 'd' if k=='day' else 'n'
    expected = {f'stage\\m01{light}\\m01a{room:02}{light}\\m01a{room:02}{light}' for room in (1,6)}
    require(len(item['changed'])==2 and set(item['changed'])==expected,
            'Expected only the meadow and trail visual models')
    turf = item['turf']
    require(turf['variant']==k and turf['material']=='grd01_BM' and turf['vertices']>0
            and turf['faces']>0 and sum(turf['area1_opacity'].values())>0,
            'Incomplete meadow grass or trail transition')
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
    # Verdant. Sylvan already contains the repair and cannot be its own baseline.
    result['grade'] = floor_check(folder, ROOT/('verdant-stage-'+k))
    result['seams'] = edges(path,k)
    result['measured'] = replay(k,stage=path)
    result['boom'] = camera(k,path)
    validate_report(k,result,load(SYLVAN)['builds'][k],file_hash(BASE/'Routes.json'))
    return result


def _pins(data, builds, generation):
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
    edits = [('Sylvan matches the western slope to its walking and projectile floors.',
              'Meadow blends the western Area 6 grass into the trail on the Sylvan floor.'),
             ('sylvan-field-$variant','meadow-field-$variant')]
    for k,item in builds.items():
        require(item['variant']==k and item['folder']=='meadow-field-'+k and item['source']==PINS[k],
                'Expected release stages derived from Sylvan')
        require(re.fullmatch('[a-f0-9]{64}',item['stage']) and item['stage'] not in PINS.values(),
                'Invalid Meadow stage hash')
        edits.append((PINS[k].upper(),item['stage'].upper()))
    for left,right in edits:
        before,after = (right,left) if reverse else (left,right)
        require(source.count(before.encode())==1 and after.encode() not in source,
                'Unexpected launcher bytes for '+before)
        source = source.replace(before.encode(),after.encode())
    if not reverse:
        _pins(source,builds,'meadow')
    return source


def verified_sylvan(builds, *, base=BASE, launch=LAUNCH):
    """Verify each installed successor and recover the exact Sylvan launcher."""
    old = load(base/'Sylvan/Installed.json')
    route_hash = file_hash(base/'Routes.json')
    require(set(builds)==set(PINS),'Expected three Meadow surveys')
    for k,item in builds.items():
        validate_report(k,item,old['builds'][k],route_hash)
    source = launch.read_bytes()
    record = base/'Meadow/Installed.json'
    snapshot = base/'Meadow/PreviousLauncher.ps1.txt'
    successor = base/'Thicket/Installed.json'
    if successor.exists():
        from verify_thicket_package import verified_meadow
        require(record.is_file(), 'Thicket requires the Meadow installation record')
        current = load(successor)['builds']
        present,source = verified_meadow(current,base=base,launch=launch)
        require(present, 'Unverified Thicket launcher')
    if record.exists():
        installed = load(record)
        require(installed['builds']==normalized(builds) and installed['previous']==old['launcher'],
                'Installed Meadow data differs from verification')
        require(sha256(source).hexdigest()==installed['launcher'], 'Meadow launcher changed')
        # A public checkout may omit the historical script. Reversing the
        # versioned edits must reproduce its independently recorded hash.
        prior = replacement(source,builds,reverse=True)
        if snapshot.exists():
            require(snapshot.read_bytes()==prior, 'Sylvan snapshot differs from the verified predecessor')
        require(source==replacement(prior,builds), 'Unexpected Meadow launcher changes')
    else:
        prior = source
        if snapshot.exists():
            require(snapshot.read_bytes()==prior,'Stale Sylvan snapshot')
        replacement(prior,builds)
    require(sha256(prior).hexdigest()==old['launcher'], 'Incorrect Sylvan launcher identity')
    _pins(prior,old['builds'],'sylvan')
    return record.exists(),prior


def verify_launch(builds, *, base=BASE, launch=LAUNCH):
    """Retain the boolean result used by the Meadow installation checks."""
    return verified_sylvan(builds,base=base,launch=launch)[0]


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
            print('Verified Meadow and the active Larch launcher.')
        elif (BASE/'Thicket/Installed.json').exists():
            print('Verified Meadow and the active Thicket launcher.')
        else:
            print('Verified installed Meadow.' if current else 'Verified Meadow candidates. Sylvan remains active.')


if __name__=='__main__':
    main()
