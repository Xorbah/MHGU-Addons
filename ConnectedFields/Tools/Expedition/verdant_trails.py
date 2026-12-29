"""Build Verdant from pinned Canopy archives and the pre-dressing Fern trail.
Only replace the five changed scenery models. Verify the rest byte for byte.
"""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

import numpy as np

import canopy_trails as prior
from canopy_trails import BASE,HERE,file_hash
from fern_paths import archive,buffers

PINS = {'day': 'c95168afb46b8f5133bd43f2c631462349ba055a96d8f714eb3ce5004c276385',
        'night': '6ec5b23c88029337d7b425b27e00e01e66f4c1d418976767cc5a1ead477fab67',
        'sync': '1774afb1f47748f9b8e7828a62ab68012ef856de3e69881da385eb51ecb34e0f'}


def prepare(originals,key,trail):
    from field import mod
    import canopy_eaves,canopy_camera,canopy_pass,canopy_clearance,canopy_underlay
    import verdant_camera,verdant_sky,verdant_edges,verdant_horizon,verdant_fragments
    night=key!='day'
    paths=json.loads((BASE/'Routes.json').read_text())['paths']
    gates=list(prior.endpoints(paths))
    if len(gates)!=36:raise ValueError('Expected all eighteen routes')
    # Reuse the original order. The level-camera correction must precede
    # projection or leaves will float on the previous shoulder positions.
    for repair in (canopy_eaves.patch,canopy_camera.patch,canopy_pass.patch):
        trail,_=repair(trail,key)
    for repair in (canopy_clearance.patch,canopy_underlay.patch):
        trail,_=repair(trail,night)
    trail,level=verdant_camera.patch(trail,night)
    trail,horizon=verdant_horizon.patch(trail,key)
    styled,_=prior.retone(trail,gates,night)
    model=mod.parse(styled)
    changed,sky={},{}
    for room in (3,8):
        changed[room],sky[str(room)]=verdant_sky.patch(originals[room],key,room)
    changed[7],rock=verdant_fragments.patch(originals[7],key,7)
    layers,visits=prior.transitions(model,{**originals,**changed},paths,night)
    shrubs,changed[6],edges=verdant_edges.layers(model,originals,night)
    changed[1],stats=prior.append_layers(styled,night,layers+shrubs)
    changed[1],cuts=verdant_fragments.patch(changed[1],key,1)
    return changed,dict(variant=key,level=level,rock=rock,cuts=cuts,horizon=horizon,sky=sky,edges=edges,ends=visits,batches=stats)


def build(key, folder=None, write=False):
    import canopy_camera
    from field import ROOT, MOD, entries, arcpack, mod
    source=ROOT/('canopy-field-'+key)
    fern=ROOT/('fern-field-'+key)
    folder=folder or ('verdant-stage-'+key)
    target=ROOT/folder
    if target.resolve().parent!=ROOT.resolve() or not target.name.startswith('verdant-'):
        raise ValueError('Use a fresh verdant-* directory in the development workspace.')
    if write and target.exists():raise FileExistsError(target)
    arc=archive(key)
    if file_hash(source/arc)!=PINS[key]:raise ValueError('Unexpected Canopy stage')
    if file_hash(fern/arc)!=prior.PINS[key]:raise ValueError('Unexpected Fern base')
    rows=entries(source/arc)
    suffix='d' if key=='day' else 'n'
    names={}
    for i in range(12):
        idx,=[j for j,(n,t,_) in enumerate(rows) if t==MOD and n.endswith(f'm01a{i:02}'+suffix)]
        names[i]=idx
    originals={i:rows[idx][2] for i,idx in names.items()}
    earlier=entries(fern/arc)
    assert [r[:2] for r in rows]==[r[:2] for r in earlier]
    updated,report=prepare(originals,key,earlier[names[1]][2])
    result=list(rows)
    for room,blob in updated.items():
        idx=names[room]
        result[idx]=(*rows[idx][:2],blob)
    expected=(1,3,6,7,8)
    assert sorted(updated)==list(expected)
    assert [i for i in range(len(rows)) if rows[i]!=result[i]]==sorted(names[i] for i in expected)
    def other(path):
        return {p.relative_to(path).as_posix():file_hash(p) for p in (path/'mods').rglob('*')
                if p.is_file() and p!=path/arc}
    baseline=other(source)
    assert len(baseline)>=4
    src=mod.parse(originals[1])
    dst=mod.parse(updated[1])
    first=63 if key=='day' else 72
    end=src['mesh_list'][first+53]['indexStart']*2
    assert src['ib'][:end]==dst['ib'][:end]
    assert src['mesh_list'][:first+53]==dst['mesh_list'][:first+53]
    assert np.array_equal(buffers(src,first),buffers(dst,first))
    assert all(c['trail_surface']>0 and c['local_floor']>0 for c in report['ends'])
    from verify_cairn_camp import ground
    floor,digest=ground(source)
    assert digest==canopy_camera.GROUND
    background=[layer for i in range(12) if i!=1
                for layer in canopy_camera._scene(mod.parse(updated.get(i,originals[i])),i)]
    stats=canopy_camera.camera(updated[1],key,background=background, floor=canopy_camera.nearby(floor))
    report['camera']=stats
    if write:
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-verdant-') as tmp:
            stage=Path(tmp)/'result'
            shutil.copytree(source/'mods',stage/'mods')
            (stage/arc).write_bytes(arcpack.build(result,1))
            assert other(stage)==baseline
            assert entries(stage/arc)==result
            stage.rename(target)
    else:
        assert other(target)==baseline and entries(target/arc)==result
    report.update(folder=folder,source=PINS[key],stage=file_hash(target/arc),unmodified=baseline,
                  deck_triangles=len(buffers(dst,first))//3,entries=len(rows),
                  changed=[rows[names[i]][0] for i in expected])
    return report


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions before packing or verifying stages.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant',choices=[*PINS,'all'])
    parser.add_argument('--build',action='store_true')
    parser.add_argument('--folder')
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    if args.folder and args.variant=='all':parser.error('Choose a single variant for --folder.')
    reports={}
    for k in PINS if args.variant=='all' else [args.variant]:
        print('Checking',k,flush=True)
        r=build(k,args.folder,args.build)
        reports[k]=r
        print(r['stage'],r['batches'],r['camera']['after'],flush=True)
    if args.report:
        with args.report.open('x') as out:json.dump(reports,out,indent=2,allow_nan=False)
