"""Regenerate Sylvan in memory, verify packed floors and camera, then check launch pins."""
import argparse
import json

from sylvan_trails import HERE,BASE,PINS,build,file_hash
from sylvan_ground import require
from fern_paths import archive

OUT=BASE/'Sylvan'
LAUNCH=HERE.parent/'Start-Field.ps1'
INSTALLED=OUT/'Installed.json'


def checked(k):
    from field import ROOT
    from verify_canopy_views import check as replay
    from verify_verdant_boom import check as camera
    from verify_sylvan_grade import edges,floor_check
    result=build(k)
    folder=ROOT/result['folder']
    path=folder/archive(k)
    result['grade']=floor_check(folder,ROOT/('verdant-stage-'+k))
    require(result['grade']['archive']==result['ground']['sha256'],'Floor survey mismatch')
    result['seams']=edges(path,k)
    recorded=result['measured']=replay(k,stage=path)
    require(recorded['poses']==26 and not recorded['blocked'],'Recorded view obstruction')
    boom=result['boom']=camera(k,path)
    require(boom['archive_sha256']==result['stage'],'Camera survey mismatch')
    require(not boom['normal']['changed'] and not boom['normal']['solid_poses'],'Ordinary camera changed')
    require(not boom['low']['after']['solid_poses'],'Level camera obstruction')
    require(not boom['camp']['after']['volume'] and not boom['camp']['after']['center'],'Camp view contact')
    require(not any(d['modeled']['solid_poses'] for d in boom['measured'].values()),'Measured camera obstruction')
    return result


def verify_launch(builds, *, base=BASE, launch=LAUNCH):
    # Recover the historical bytes only after checking all installed successors.
    from hashlib import sha256 as digest_bytes
    meadow=base/'Meadow/Installed.json'
    if meadow.exists() or (base/'Thicket/Installed.json').exists():
        from verify_meadow_package import verified_sylvan
        require(meadow.is_file(),'Missing intermediate Meadow installation')
        current=json.loads(meadow.read_text(encoding='utf-8-sig'))['builds']
        installed,data=verified_sylvan(current,base=base,launch=launch)
        require(installed,'Meadow launcher does not match its manifest')
    else:
        data=launch.read_bytes()
    require(b'sylvan-field-$variant' in data and b'verdant-view-$variant' in data,'Wrong field or camera')
    for r in builds.values():
        for digest in (r['stage'],r['module']['dll'],r['ground']['sha256']):
            require(data.count(digest.upper().encode())==1,'Wrong launch pin')
    record=base/'Sylvan/Installed.json'
    if record.exists():
        manifest=json.loads(record.read_text(encoding='utf-8-sig'))
        require(json.loads(json.dumps(builds))==manifest['builds'],'Rebuilt measurements differ')
        require(digest_bytes(data).hexdigest()==manifest['launcher'],'Launcher changed')


def main():
    if not __debug__:raise RuntimeError('Run with Python assertions enabled.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    builds={}
    for k in PINS:
        builds[k]=checked(k)
        print(k, builds[k]['stage'],builds[k]['seams'],flush=True)
    verify_launch(builds)
    print('Verified the three fields, floor records, camera responses and launcher hashes.')


if __name__=='__main__':main()
