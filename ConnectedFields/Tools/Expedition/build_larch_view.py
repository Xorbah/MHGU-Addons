"""Build or verify the paired Larch HUD from the verified Thicket module.

Without --build this command only reads existing files. It never activates
a launcher, rebuilds a map or writes to a game profile.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from canopy_trails import HERE, BASE, file_hash
from build_thicket_view import module as prior, DLL, MODULE
from sylvan_ground import require


HEADERS = ('larch_flight.h',)
SOURCES = {
    'combat.h': 'f5d5405fd20b257b622313ff0bb9f2b208d6b555e64f963e07fd9a91140ed8af',
    'hud.c': '1f1456a63e6b385eb3b4260a015d58e990d1f98a027ce250ae1ffc1c117903c2',
    'build.sh': 'bdd0364e20324daaaed4da2137e80daf018c588aaa13b649badfe98398cd1c53',
}
TAGS = (b'[larch] flight', b'[larch-ground] sample', b'[larch-ground] pause', b'[thicket] collision', b'[thicket] replay',
        b'[thicket] approach', b'[thicket] interrupted-land', b'[thicket] relock',
        b'[thicket] cart hold', b'[thicket] resumed', b'[flight-retry]', b'[verdant]')
CHANGED = {DLL.as_posix(), 'hud_src/CircularHUD.dll', 'hud_src/combat.h',
           'hud_src/larch_flight.h'}


def inventory(folder):
    return {p.relative_to(folder).as_posix(): file_hash(p)
            for sub in ('hud_src', 'engine_modules') for p in (folder/sub).rglob('*')
            if p.is_file() and p.relative_to(folder).as_posix() not in CHANGED}


def module(key='sync', write=False):
    """Return the module record. Only the paired variant can be staged."""
    from field import ROOT
    require(__debug__, 'Run with Python assertions enabled')
    require(key in ('day', 'night', 'sync') and (key=='sync' or not write),
            'Only the paired variant may be built')
    installed = json.loads((BASE/'Thicket/Installed.json').read_text(encoding='utf-8-sig'))
    baseline = prior(key)
    require(baseline==installed['builds'][key]['module'], 'Changed Thicket base module')
    if key!='sync':
        return baseline
    from larch_build import integrate
    require(baseline['folder']=='thicket-view-sync', 'Unexpected paired HUD input')
    old = ROOT/baseline['folder']
    source = old/'hud_src'
    target = ROOT/'larch-paired-sync'
    if write and target.exists():
        raise FileExistsError(target)
    for name, pin in SOURCES.items():
        require(file_hash(source/name)==pin, 'Changed Thicket input '+name)
    header = HERE/HEADERS[0]
    require(not (source/header.name).exists(), 'Thicket input already modified')
    text = (source/'combat.h').read_text(encoding='utf-8')
    updated = integrate(text)
    require(updated!=text and updated.count('#include "larch_flight.h"')==1,
            'Larch flight observer missing or duplicated')
    # Preserve the verified on-disk newline convention on every platform.
    generated = updated.replace('\r\n','\n').replace('\n','\r\n').encode('utf-8')
    original = inventory(old)
    def verify(path):
        require((path/'hud_src/combat.h').read_bytes()==generated, 'Changed Larch observer')
        require(file_hash(path/'hud_src'/header.name)==file_hash(header), 'Changed flight policy')
        require(inventory(path)==original, 'Unrelated HUD, shader or stream change')
        require(file_hash(path/DLL)==file_hash(path/'hud_src/CircularHUD.dll')!=baseline['dll'],
                'Unexpected paired module output')
        blob = (path/DLL).read_bytes()
        for tag in TAGS:
            require(tag in blob, 'Missing trace marker '+tag.decode('ascii'))
    if write:
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='tmp-larch-') as folder:
            trial = Path(folder)/'stage'
            for sub in ('hud_src', 'engine_modules'):
                shutil.copytree(old/sub,trial/sub,ignore=shutil.ignore_patterns('CircularHUD.dll'))
            work = trial/'hud_src'
            (work/'combat.h').write_bytes(generated)
            shutil.copyfile(header,work/header.name)
            subprocess.run(['wsl.exe','--cd',str(work),'--exec','bash','build.sh','./CircularHUD.dll'],
                           check=True)
            shutil.copyfile(work/'CircularHUD.dll',trial/DLL)
            verify(trial)
            shutil.copytree(trial,target)
    verify(target)
    return dict(folder=target.name, source=SOURCES, headers={header.name:file_hash(header)},
                dll=file_hash(target/DLL), original=baseline['dll'],
                stream=file_hash(target/MODULE/'frontier.bin'), extension=baseline['extension'])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--build',action='store_true',help='Compile in a new private staging tree')
    print(json.dumps(module(write=cli.parse_args().build),indent=2))
