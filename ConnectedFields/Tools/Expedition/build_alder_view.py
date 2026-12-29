"""Build the paired observer in a new directory. No changes to saves or stages."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import build_larch_view as old
from canopy_trails import HERE, BASE, file_hash
from sylvan_ground import require

HEADERS = ('alder_ground.h', 'alder_hp.h', 'alder_hook.h', 'coppice.h')
SOURCES = {**old.SOURCES, 'combat.h': 'aaaf467213487c40ac0dec93ad1fba5d29d0b022e029db5f8b4f1d411bad4290'}
FOLDER = 'alder-paired-sync'
STARTUP = '[alder] bounded Area 5 ground recovery active'


def render(source):
    from alder_ground_build import integrate
    from alder_transform import transform
    from alder_labels import integrate as labels
    from coppice_build import integrate as monitor
    text = labels(transform(monitor(integrate(source,active=True))))
    tag = '    if(trace)host->log("[larch] routes 4 to 1 and 2 to 1 armed for observation\\n");'
    require(text.count(tag)==1, 'Unexpected startup trace')
    return text.replace(tag,tag+'\n    if(trace)host->log("'+STARTUP+'\\n");')


def module(key='sync',write=False):
    from field import ROOT
    require(__debug__ and key in ('day','night','sync') and (not write or key=='sync'),
            'Build only a paired observer with assertions enabled')
    prev = json.loads((BASE/'Larch/Installed.json').read_text(encoding='utf-8-sig'))['builds'][key]['module']
    require(old.module(key)==prev,'Changed Larch predecessor')
    if key!='sync':
        return prev
    source, target = ROOT/prev['folder'], ROOT/FOLDER
    require(source.name=='larch-paired-sync','Unexpected baseline')
    if write and target.exists():
        raise FileExistsError(target)
    for name,pin in SOURCES.items():
        require(file_hash(source/'hud_src'/name)==pin,'Unexpected Larch source '+name)
    generated = render((source/'hud_src/combat.h').read_text(encoding='utf-8'))
    body = generated.replace('\r\n','\n').replace('\n','\r\n').encode('utf-8')
    extras = {'hud_src/'+name:file_hash(HERE/name) for name in HEADERS}
    baseline = old.inventory(source)
    # Larch excludes its own header when checking its Thicket predecessor.
    baseline['hud_src/larch_flight.h'] = file_hash(source/'hud_src/larch_flight.h')
    require(not extras.keys() & baseline.keys(), 'Repeated Alder transform')

    def verify(path):
        actual = old.inventory(path)
        actual['hud_src/larch_flight.h'] = file_hash(path/'hud_src/larch_flight.h')
        require(actual=={**baseline,**extras}, 'Changed header, shader, stream or unrelated source')
        require((path/'hud_src/combat.h').read_bytes()==body, 'Different generated observer')
        binary = (path/old.DLL).read_bytes()
        require(sha256(binary).hexdigest()==file_hash(path/'hud_src/CircularHUD.dll')!=prev['dll'],
                'Unverified paired module')
        for tag in (*old.TAGS,STARTUP.encode(),b'[alder] position',b'[alder-hp] guest',b'[alder-label] %s role',b'[coppice] would-restore'):
            require(tag in binary,'Missing observer '+tag.decode())

    if write:
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-alder-') as tmp:
            stage = Path(tmp)/'stage'
            for folder in ('hud_src','engine_modules'):
                shutil.copytree(source/folder,stage/folder,ignore=shutil.ignore_patterns('CircularHUD.dll'))
            work = stage/'hud_src'
            (work/'combat.h').write_bytes(body)
            for name in HEADERS:
                shutil.copyfile(HERE/name,work/name)
            subprocess.run(['wsl.exe','--cd',str(work),'--exec','bash','build.sh','./CircularHUD.dll'],check=True)
            shutil.copyfile(work/'CircularHUD.dll',stage/old.DLL)
            verify(stage)
            shutil.copytree(stage,target)
    verify(target)
    return dict(folder=FOLDER,source=SOURCES,headers={n:file_hash(HERE/n) for n in HEADERS},
                dll=file_hash(target/old.DLL),original=prev['dll'],stream=prev['stream'],extension=prev['extension'])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--build',action='store_true',help='Compile into a fresh paired module directory')
    print(json.dumps(module(write=cli.parse_args().build),indent=2))
