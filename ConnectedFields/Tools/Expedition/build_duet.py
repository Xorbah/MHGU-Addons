"""Assemble the paired night builds. Diagnostics stay outside the release module."""
from pathlib import Path
import hashlib
import json
import subprocess
import shutil
from field import HERE, ROOT
import pair_hits
import duet_echo
import duet_stall

BASE = HERE.parents[1]/'Review/Expedition'
SRC = ROOT/'frontier/hud_src/combat.h'
MODULE = Path('engine_modules/CircularHUD')
FLAG = ROOT/'duet0/enable-stall'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def diagnostic(code):
    code=duet_stall.instrument(duet_echo.instrument(code),FLAG)
    hook='    /* On the owner, hitsync has already restored an ignored peer copy here. */'
    assert code.count(hook)==1
    return code.replace(hook,r'''    if(trace && local_page && !who && (word(info+0x1b6)&65535)<10000)
        host->log("[duet-contact] frame %llu shot %d amount %d target %08x hp %u clock %.6f\n",
            (unsigned long long)*frame,shot,amount,en,word(info+0x370),seconds());
'''+hook)


def build():
    code=pair_hits.integrate(SRC.read_text())
    assert '[flight-lift]' in code and '[flight-retry]' in code and 'echo_ground(p.pos)' in code
    prior=json.loads((BASE/'Recovery/Pool/Build.json').read_text())
    result=dict(sources={k:digest(HERE/k) for k in [*prior['sources'],'ascent.h']},
                probes={k:digest(HERE/k) for k in ['build_duet.py','duet_echo.py','duet_stall.py']})
    for key in ('test','release'):
        folder=ROOT/('duet-'+key)
        src=folder/'hud_src'
        assert not (ROOT/'duet0/pid.txt').exists()
        for path in ['hud_src/hud.c','hud_src/build.sh',MODULE/'frontier.bin',MODULE/'circular.frag']:
            assert digest(folder/path)==digest(ROOT/'frontier-night'/path)
        (src/'combat.h').write_text(diagnostic(code) if key=='test' else code)
        subprocess.run(['wsl.exe','--cd',str(src),'--exec','bash','build.sh','./CircularHUD.dll'],check=True)
        dll=src/'CircularHUD.dll'
        data=dll.read_bytes()
        for tag in [b'[duet-contact]',b'[duet-stall]',b'[echo-shadow]',b'[echo-live]']:
            assert (tag in data)==(key=='test'),tag
        assert b'[flight-retry]' in data and b'[flight-lift]' in data and b'[test-delay]' not in data
        shutil.copy2(dll,folder/MODULE/dll.name)
        result[key]=dict(hud=digest(dll),combat=digest(src/'combat.h'))
    (BASE/'Duet/Build.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['test'],result['release'])


if __name__=='__main__':
    build()
