"""Compile the camera extension in fresh private Expedition modules only.

Inputs are the three previously verified local HUD source trees with local
shaders and texture streams. No assets or binaries are distributed here.
"""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import tempfile
from canopy_trails import HERE,file_hash

INPUTS={
    'night':('frontier-night','be4f44f12d134170d45c04af9b6b89e2864caf521d369fad72ca091418c7270d'),
    'day':('frontier','578aa7b35daba5bb9ecb0d708a29fb528185a125bdcd3ef2840dfba6bff0ad6b'),
    'sync':('cairn-release','efeefe1c6a61a2a9dbc3fc3d843b2d985aa9b336b44dfd62e2ed02abb457e0fd'),
}
MODULE=Path('engine_modules/CircularHUD')
DLL=MODULE/'CircularHUD.dll'


def extend(text):
    start='static void camera_matrix(GuestCpu *cpu,uint32_t fn){'
    read='!guest(dest,m,64))return;'
    if text.count(start)!=1 or text.count(read)!=1 or 'verdant_view' in text:
        raise ValueError('Unrecognized or already patched view observer')
    text=text.replace(start,'#include "verdant_boom.h"\n'+start)
    return text.replace(read,read+'\n    if(fn==VIEW)verdant_view(cam,dest,m);')


def module(key,write=False):
    from field import ROOT
    name,pin=INPUTS[key]
    source=ROOT/name
    result=ROOT/('verdant-view-'+key)
    header=HERE/'verdant_boom.h'
    original=source/'hud_src/combat.h'
    if file_hash(original)!=pin:
        raise ValueError('Expected the verified Expedition combat source for '+name)
    updated=extend(original.read_text())
    if write:
        if result.exists():raise FileExistsError(result)
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='tmp-field-view-') as folder:
            dest=Path(folder)/'stage'
            work=dest/'hud_src'
            shutil.copytree(source/'hud_src',work,ignore=shutil.ignore_patterns('*.dll'))
            shutil.copytree(source/'engine_modules',dest/'engine_modules',ignore=shutil.ignore_patterns('*.dll'))
            (work/'combat.h').write_text(updated)
            shutil.copy2(header,work/header.name)
            subprocess.run(['wsl.exe','--cd',str(work),'--exec','bash','build.sh','./CircularHUD.dll'],check=True)
            shutil.copy2(work/'CircularHUD.dll',dest/DLL)
            # WSL may keep a directory handle briefly after the compiler exits.
            shutil.copytree(dest,result)
    assert (result/'hud_src/combat.h').read_text()==updated
    assert file_hash(header)==file_hash(result/'hud_src'/header.name)
    def inventory(path):
        return {p.relative_to(path).as_posix():file_hash(p) for sub in ['hud_src','engine_modules']
                for p in (path/sub).rglob('*') if p.is_file()
                and p.name not in ('combat.h','CircularHUD.dll','verdant_boom.h')}
    assert inventory(source)==inventory(result)
    assert (result/'engine_modules/enabled.txt').read_text(encoding='utf-8-sig').strip()=='CircularHUD'
    assert file_hash(result/DLL)==file_hash(result/'hud_src/CircularHUD.dll')!=file_hash(source/DLL)
    assert b'[verdant] frame' in (result/DLL).read_bytes()
    return dict(folder=result.name,source=pin,extension=file_hash(header),dll=file_hash(result/DLL),
                original=file_hash(source/DLL),stream=file_hash(result/MODULE/'frontier.bin'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('variant',choices=[*INPUTS,'all'])
    cli.add_argument('--build',action='store_true')
    a=cli.parse_args()
    for key in INPUTS if a.variant=='all' else [a.variant]:
        print(key,json.dumps(module(key,a.build)),flush=True)
