"""Filter the Meadow grass and select the paired gameplay update for local sync."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from fern_paths import archive
from canopy_trails import BASE, HERE, file_hash
from sylvan_ground import MAP, require

PINS = {'day':'461e4d547f838b3a6edcf0ab2bdd97385c96e23844b522b98852b0ba6774d444',
        'night':'4647f5eee0c64f9cd18b40976e3a2a11aa5878ce0e5e68d978db0cf95eef7c74',
        'sync':'420202837acc89053d306cce1ac0da51b8f4d48eed656fb54e603ae67551e7f8'}


def build(key,folder=None,write=False):
    from field import ROOT, MOD, entries, arcpack
    from build_thicket_view import module
    import thicket_turf
    folder=folder or 'thicket-field-'+key
    source=ROOT/('meadow-field-'+key)
    target=ROOT/folder
    require(target.resolve().parent==ROOT.resolve() and target.name.startswith('thicket-')
            and target.name==folder, 'Choose a thicket-* stage folder under the field lab')
    if write and target.exists():
        raise FileExistsError(target)
    arc=archive(key)
    require(file_hash(source/arc)==PINS[key], 'Unexpected Meadow scenery')
    manifest=json.loads((BASE/'Meadow/Installed.json').read_text(encoding='utf-8-sig'))['builds'][key]
    require(manifest['stage']==PINS[key], 'Meadow manifest mismatch')
    view=module(key)
    require(view['original' if key=='sync' else 'dll']==manifest['module']['dll'], 'Unexpected camera module')
    def others(root):
        return {p.relative_to(root).as_posix():file_hash(p) for p in (root/'mods').rglob('*')
                if p.is_file() and p not in (root/arc,root/MAP)}
    baseline=others(source)
    require(len(baseline)==3 and all(manifest['unmodified'][p]==h for p,h in baseline.items()),
            'Source quests differ from Meadow')
    ground=(source/MAP).read_bytes()
    physical=manifest['ground']
    require(file_hash(source/MAP)==physical['sha256'], 'Unexpected Meadow collision')
    rows=entries(source/arc)
    suffix='d' if key=='day' else 'n'
    names={}
    for room in range(12):
        names[room],=[i for i,(name,t,_) in enumerate(rows) if t==MOD and name.endswith(f'm01a{room:02}'+suffix)]
    current={room:rows[i][2] for room,i in names.items()}
    current[1],current[6],turf=thicket_turf.patch(current[1],current[6],key)
    result=list(rows)
    for room,blob in current.items():
        i=names[room]
        result[i]=(*rows[i][:2],blob)
    changed=[i for i,(before,after) in enumerate(zip(rows,result,strict=True)) if before!=after]
    require(set(changed)=={names[6]},
            'Unexpected scenery changes')
    def validate(path):
        require(others(path)==baseline,'Quest or file set changed')
        require((path/MAP).read_bytes()==ground,'Incorrect field collision archive')
        require(entries(path/arc)==result,'Scenery failed to round trip')
    if write:
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-thicket-') as tmp:
            stage=Path(tmp)/'result'
            shutil.copytree(source/'mods',stage/'mods')
            (stage/arc).write_bytes(arcpack.build(result,1))
            validate(stage)
            stage.rename(target)
    else:
        validate(target)
    return dict(variant=key,folder=folder,source=PINS[key],stage=file_hash(target/arc),
                unmodified=baseline,ground=physical,module=view,entries=len(rows),
                changed=[rows[i][0] for i in changed],turf=turf)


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
        print(k,r['folder'],r['stage'],r['changed'],r['ground']['sha256'],flush=True)
