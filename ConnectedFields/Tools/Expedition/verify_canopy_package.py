"""Regenerate and check all three stages and the pinned launcher hashes."""
import argparse
import json
from pathlib import Path
from canopy_trails import HERE, BASE, PINS, build, file_hash
from fern_paths import archive
from canopy_sightlines import analyze

OUT=BASE/'Canopy'
LAUNCH=HERE.parent/'Start-Field.ps1'
INSTALLED=OUT/'Installed.json'


def checked(k,folder=None):
    from field import ROOT
    stage=build(k,folder)
    survey=analyze(k,ROOT/stage['folder']/archive(k))
    assert stage['stage']==survey['archive_sha256']
    counts=survey['counts']
    total=0
    for mode,c in counts.items():
        if mode=='recorded':
            assert not c['solid_axis'] and not c['solid_near'], (mode,c)
        elif mode in ('follow','turn','turns'):
            assert not c['solid_axis'] and not c['solid_near'], (mode,c)
            total+=c['poses']
    assert total==45774, counts
    assert len(stage['ends'])==36 and len({tuple(x['trail']) for x in stage['ends']})==18
    for hit in stage['camera']['low_12deg_contacts']:
        assert 'ground_collision' in hit['parts']
        assert not any(p.startswith('1/') and int(p[2:])>=(116 if k=='day' else 125) for p in hit['parts'])
    print(k,stage['stage'],counts,flush=True)
    return stage,survey


def main():
    if not __debug__:raise RuntimeError('Run with Python assertions enabled.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reports',type=Path,help='New directory for the per-pose camera audit')
    a=parser.parse_args()
    if a.reports:a.reports.mkdir(parents=True,exist_ok=False)
    results={}
    for k in PINS:
        results[k],survey=checked(k)
        if a.reports:
            with (a.reports/(k+'.json')).open('x') as f:json.dump(survey,f,indent=2,allow_nan=False)
    if INSTALLED.exists():
        manifest=json.loads(INSTALLED.read_text())
        assert all(manifest['builds'][k]['stage']==r['stage'] for k,r in results.items())
    data=LAUNCH.read_bytes()
    if b'verdant-stage-$variant' in data:
        next_stage=json.loads((BASE/'Verdant/Installed.json').read_text())['builds']
        assert all(results[k]['stage']==next_stage[k]['source'] for k in results)
    else:
        assert b'canopy-field-$variant' in data
        for r in results.values():assert data.count(r['stage'].upper().encode())==1
    print('Verified three regenerated Canopy stages, terrain, collision and camera sweeps.')


if __name__=='__main__':main()
