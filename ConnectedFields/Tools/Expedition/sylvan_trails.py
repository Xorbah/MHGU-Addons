"""Build Sylvan scenery and matching walking and projectile floors from Verdant."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from fern_paths import archive
from canopy_trails import BASE, HERE, file_hash
from sylvan_ground import MAP, patch as grade_map, require

PINS = {'day':'8c127556aeb1ea3b033492067a98be5e4bca512de507f597d09308bfadd9427d',
        'night':'845b1b5e60047124d156f6f86c3cd83c4b395a945844892db5799752a21afaee',
        'sync':'57108d9627e601b642f071ff8607e9bbd5c7d0e681a4d2ed2dfcdf10d8ad2bc9'}


def build(key,folder=None,write=False):
    from field import ROOT, MOD, entries, arcpack
    from build_verdant_view import module
    import sylvan_sky, sylvan_west, sylvan_turf, sylvan_rim
    folder=folder or 'sylvan-field-'+key
    source=ROOT/('verdant-stage-'+key)
    target=ROOT/folder
    require(target.resolve().parent==ROOT.resolve() and target.name.startswith('sylvan-')
            and target.name==folder, 'Choose a sylvan-* stage folder under the field lab')
    if write and target.exists():
        raise FileExistsError(target)
    arc=archive(key)
    require(file_hash(source/arc)==PINS[key], 'Unexpected Verdant scenery')
    manifest=json.loads((BASE/'Verdant/Installed.json').read_text(encoding='utf-8-sig'))['builds'][key]
    require(manifest['stage']==PINS[key], 'Verdant manifest mismatch')
    view=module(key)
    require(view['dll']==manifest['module']['dll'], 'Unexpected camera module')
    def others(root):
        return {p.relative_to(root).as_posix():file_hash(p) for p in (root/'mods').rglob('*')
                if p.is_file() and p not in (root/arc,root/MAP)}
    baseline=others(source)
    require(len(baseline)==3 and all(manifest['unmodified'][p]==h for p,h in baseline.items()),
            'Source quests differ from Verdant')
    ground,physical=grade_map((source/MAP).read_bytes())
    rows=entries(source/arc)
    suffix='d' if key=='day' else 'n'
    names={}
    for room in range(12):
        names[room],=[i for i,(name,t,_) in enumerate(rows) if t==MOD and name.endswith(f'm01a{room:02}'+suffix)]
    current={room:rows[i][2] for room,i in names.items()}
    skyline={}
    for room in sylvan_sky.ROOMS:
        current[room],skyline[str(room)]=sylvan_sky.patch(current[room],key,room)
    current[1],current[6],west=sylvan_west.patch(current[1],current[6],key)
    current[1],current[6],turf=sylvan_turf.patch(current[1],current[6],key)
    current[0],rim=sylvan_rim.patch(current[0],key)
    rim['coverage']=sylvan_rim.coverage(rows[names[0]][2],current[0],key)
    result=list(rows)
    for room,blob in current.items():
        i=names[room]
        result[i]=(*rows[i][:2],blob)
    changed=[i for i,(before,after) in enumerate(zip(rows,result,strict=True)) if before!=after]
    require(set(changed)=={names[r] for r in (*sylvan_sky.ROOMS,0,1,6)},
            'Unexpected scenery changes')
    def validate(path):
        require(others(path)==baseline,'Quest or file set changed')
        require((path/MAP).read_bytes()==ground,'Incorrect field collision archive')
        require(entries(path/arc)==result,'Scenery failed to round trip')
    if write:
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-sylvan-') as tmp:
            stage=Path(tmp)/'result'
            shutil.copytree(source/'mods',stage/'mods')
            (stage/MAP).write_bytes(ground)
            (stage/arc).write_bytes(arcpack.build(result,1))
            validate(stage)
            stage.rename(target)
    else:
        validate(target)
    return dict(variant=key,folder=folder,source=PINS[key],stage=file_hash(target/arc),
                unmodified=baseline,ground=physical,module=view,entries=len(rows),
                changed=[rows[i][0] for i in changed],sky=skyline,west=west,turf=turf,rim=rim)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions before packing or verifying stages.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant',choices=[*PINS,'all'])
    parser.add_argument('--build',action='store_true',help='Create fresh stages in the development workspace')
    parser.add_argument('--folder')
    parser.add_argument('--reports',type=Path)
    args=parser.parse_args()
    if args.folder and args.variant=='all':parser.error('Choose one variant with --folder')
    for k in PINS if args.variant=='all' else [args.variant]:
        r=build(k,args.folder,args.build)
        if args.reports:
            args.reports.mkdir(exist_ok=True,parents=True)
            with (args.reports/(r['folder']+'.json')).open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
        print(k,r['folder'],r['stage'],r['changed'],r['ground'],flush=True)
