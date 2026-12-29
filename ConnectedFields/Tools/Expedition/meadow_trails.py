"""Feather the western Area 6 grass transition over an intact Sylvan floor."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from fern_paths import archive
from canopy_trails import BASE, HERE, file_hash
from sylvan_ground import MAP, require

PINS = {'day':'5d9dea3208ad416df0d340e5b7695014e3fbfd7df10eb3fd4c426134ed79c1e8',
        'night':'4225287b301c033bdd1897d466de99773c56b8029e2b6f44205fe37e03c14a77',
        'sync':'56ce915652e8b5966a3f4f6e1b529f69f86a39bd9ea45b3cd08d916095c199e8'}


def build(key,folder=None,write=False):
    from field import ROOT, MOD, entries, arcpack
    from build_verdant_view import module
    import meadow_turf
    folder=folder or 'meadow-field-'+key
    source=ROOT/('sylvan-field-'+key)
    target=ROOT/folder
    require(target.resolve().parent==ROOT.resolve() and target.name.startswith('meadow-')
            and target.name==folder, 'Choose a meadow-* stage folder under the field lab')
    if write and target.exists():
        raise FileExistsError(target)
    arc=archive(key)
    require(file_hash(source/arc)==PINS[key], 'Unexpected Sylvan scenery')
    manifest=json.loads((BASE/'Sylvan/Installed.json').read_text(encoding='utf-8-sig'))['builds'][key]
    require(manifest['stage']==PINS[key], 'Sylvan manifest mismatch')
    view=module(key)
    require(view['dll']==manifest['module']['dll'], 'Unexpected camera module')
    def others(root):
        return {p.relative_to(root).as_posix():file_hash(p) for p in (root/'mods').rglob('*')
                if p.is_file() and p not in (root/arc,root/MAP)}
    baseline=others(source)
    require(len(baseline)==3 and all(manifest['unmodified'][p]==h for p,h in baseline.items()),
            'Source quests differ from Sylvan')
    ground=(source/MAP).read_bytes()
    physical=manifest['ground']
    require(file_hash(source/MAP)==physical['sha256'], 'Unexpected Sylvan collision')
    rows=entries(source/arc)
    suffix='d' if key=='day' else 'n'
    names={}
    for room in range(12):
        names[room],=[i for i,(name,t,_) in enumerate(rows) if t==MOD and name.endswith(f'm01a{room:02}'+suffix)]
    current={room:rows[i][2] for room,i in names.items()}
    current[1],current[6],turf=meadow_turf.patch(current[1],current[6],key)
    result=list(rows)
    for room,blob in current.items():
        i=names[room]
        result[i]=(*rows[i][:2],blob)
    changed=[i for i,(before,after) in enumerate(zip(rows,result,strict=True)) if before!=after]
    require(set(changed)=={names[r] for r in (1,6)},
            'Unexpected scenery changes')
    def validate(path):
        require(others(path)==baseline,'Quest or file set changed')
        require((path/MAP).read_bytes()==ground,'Incorrect field collision archive')
        require(entries(path/arc)==result,'Scenery failed to round trip')
    if write:
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-meadow-') as tmp:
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
