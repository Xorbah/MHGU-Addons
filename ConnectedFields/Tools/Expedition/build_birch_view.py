"""Build the paired observer in a new directory. No changes to saves or stages."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import build_alder_view as old
from build_larch_view import inventory, DLL, TAGS
from canopy_trails import HERE, BASE, file_hash
from sylvan_ground import require

HEADERS = ('birch_floor.h','birch_chart.h','birch_end.h')
SOURCES = {**old.SOURCES, 'combat.h':'0fa73c237e7ec37e6da80f0b1d4e832d9076af723a9a4f684f8b3014058934f4'}
FOLDER = 'birch-paired-sync'
STARTUP = '[birch] paired damage settlement active'


def render(source):
    from birch_floor import integrate as settle
    from birch_hp import integrate as display
    from birch_end import integrate as terminal
    text = terminal(display(settle(source)))
    tag = '    if(trace)host->log("'+old.STARTUP+'\\n");'
    require(text.count(tag)==1, 'Unexpected startup trace')
    return text.replace(tag,tag+'\n    if(trace)host->log("'+STARTUP+'\\n");')


def module(key='sync',write=False):
    from field import ROOT
    require(__debug__ and key in ('day','night','sync') and (not write or key=='sync'),
            'Build only a paired observer with assertions enabled')
    prev = json.loads((BASE/'Alder/Installed.json').read_text(encoding='utf-8-sig'))['builds'][key]['module']
    require(old.module(key)==prev,'Changed Alder predecessor')
    if key!='sync':
        return prev
    source, target = ROOT/prev['folder'], ROOT/FOLDER
    require(source.name=='alder-paired-sync','Unexpected baseline')
    if write and target.exists():
        raise FileExistsError(target)
    for name,pin in SOURCES.items():
        require(file_hash(source/'hud_src'/name)==pin,'Unexpected Alder source '+name)
    generated = render((source/'hud_src/combat.h').read_text(encoding='utf-8'))
    body = generated.replace('\r\n','\n').replace('\n','\r\n').encode('utf-8')
    extras = {'hud_src/'+name:file_hash(HERE/name) for name in HEADERS}
    baseline = inventory(source)
    # The shared inventory helper omits the Larch flight header.
    baseline['hud_src/larch_flight.h'] = file_hash(source/'hud_src/larch_flight.h')
    require(not extras.keys() & baseline.keys(), 'Repeated Birch transform')

    def verify(path):
        actual = inventory(path)
        actual['hud_src/larch_flight.h'] = file_hash(path/'hud_src/larch_flight.h')
        require(actual=={**baseline,**extras}, 'Changed header, shader, stream or unrelated source')
        require((path/'hud_src/combat.h').read_bytes()==body, 'Different generated observer')
        binary = (path/DLL).read_bytes()
        require(sha256(binary).hexdigest()==file_hash(path/'hud_src/CircularHUD.dll')!=prev['dll'],
                'Unverified paired module')
        for tag in (*TAGS,STARTUP.encode(),old.STARTUP.encode(),b'[alder] position',b'[alder-label]',
                    b'[birch-floor]',b'[birch-chart]',b'[birch-hp]',b'[birch-end]'):
            require(tag in binary,'Missing observer '+tag.decode())

    if write:
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-birch-') as tmp:
            stage = Path(tmp)/'stage'
            for folder in ('hud_src','engine_modules'):
                shutil.copytree(source/folder,stage/folder,ignore=shutil.ignore_patterns('CircularHUD.dll'))
            work = stage/'hud_src'
            (work/'combat.h').write_bytes(body)
            for name in HEADERS:
                shutil.copyfile(HERE/name,work/name)
            subprocess.run(['wsl.exe','--cd',str(work),'--exec','bash','build.sh','./CircularHUD.dll'],check=True)
            shutil.copyfile(work/'CircularHUD.dll',stage/DLL)
            verify(stage)
            shutil.copytree(stage,target)
    verify(target)
    return dict(folder=FOLDER,source=SOURCES,headers={n:file_hash(HERE/n) for n in HEADERS},
                dll=file_hash(target/DLL),original=prev['dll'],stream=prev['stream'],extension=prev['extension'])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--build',action='store_true',help='Compile into a fresh paired module directory')
    print(json.dumps(module(write=cli.parse_args().build),indent=2))
