"""Regenerate and check all three stages and the pinned launcher hashes."""
import argparse
import json
from pathlib import Path
from verdant_trails import HERE, BASE, PINS, build, file_hash
from fern_paths import archive
from canopy_sightlines import analyze

OUT=BASE/'Verdant'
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
    from verify_canopy_views import check as replay
    from verify_verdant_edges import check as sample_edges
    path=ROOT/stage['folder']/archive(k)
    stage['measured']=replay(k,stage=path)
    assert stage['measured']['poses']==26 and not stage['measured']['blocked']
    stage['seams']=sample_edges(path,k,4)
    stage['sweeps']=counts
    low=counts['low']
    assert low['solid_axis']<=12 and low['solid_near']<=3
    from verify_verdant_boom import check as effective
    from build_verdant_view import module
    stage['module']=module(k)
    boom=stage['boom']=effective(k,path)
    assert boom['archive_sha256']==stage['stage']
    assert boom['normal']['changed']==0 and not boom['normal']['solid_poses']
    assert not boom['low']['after']['solid_poses']
    assert not boom['camp']['after']['volume'] and not boom['camp']['after']['center']
    assert not any(d['modeled']['solid_poses'] for d in boom['measured'].values())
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
    if b'sylvan-field-$variant' in data:
        sylvan=json.loads((BASE/'Sylvan/Installed.json').read_text())
        assert all(sylvan['builds'][k]['source']==r['stage'] for k,r in results.items())
        assert all(sylvan['builds'][k]['module']['dll']==r['module']['dll'] for k,r in results.items())
        print('Verified Verdant stages and the later Sylvan source hashes.')
        return
    assert b'verdant-stage-$variant' in data
    assert b'verdant-view-$variant' in data
    for r in results.values():
        for digest in (r['stage'],r['module']['dll']):assert data.count(digest.upper().encode())==1
    print('Verified three regenerated stages, terrain, collision, camera sweeps and launcher stage hashes.')


if __name__=='__main__':main()
