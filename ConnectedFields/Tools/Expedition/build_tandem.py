"""Build a logging-only copy of the installed Sync Trial HUD for a natural hunt."""
from pathlib import Path
import json
import shutil
import subprocess
from build_duet import BASE, ROOT, MODULE, digest
from verify_duet import builds
from field import HERE

ARCHIVE=BASE/'Tandem'
STAGE=ROOT/'tandem-test'
ACTIVE=ROOT/'frontier-night'


def instrument(code):
    hook='    /* On the owner, hitsync has already restored an ignored peer copy here. */'
    assert code.count(hook)==1
    code=code.replace(hook,r'''    if(trace && local_page && !who && (word(info+0x1b6)&65535)<10000)
        host->log("[duet-contact] frame %llu shot %d amount %d target %08x hp %u clock %.6f\n",
            (unsigned long long)*frame,shot,amount,en,word(info+0x370),seconds());
'''+hook)
    hook='        echo=echo_step(&echoes,epoch,p,now,action,pos,before,close_match,corroborated,owner_agrees);'
    assert code.count(hook)==1
    return code.replace(hook,hook+r'''
        if(trace && (echo || echoes.started || (initial>=1400.f && echo_ground(p.pos))))
            host->log("[echo-live] %u epoch %u tx %.6f now %.6f hp %u owner_hp %u action %u matched %d direct %d owner %d marker_age %.6f near %u anchor %u native %.2f %.2f %.2f target %.2f %.2f %.2f armed %d approved %d\n",
                p.serial,epoch,p.time,now,before,p.health,action,close_match,corroborated,owner_agrees,
                marker_age,echoes.nearby.serial,echoes.anchor.serial,pos[0],pos[1],pos[2],
                p.pos[0],p.pos[1],p.pos[2],echoes.started!=0.,echo);
''')


def check():
    prior=builds()
    active=prior['release']
    assert digest(ACTIVE/MODULE/'CircularHUD.dll')==active['hud']
    assert digest(ACTIVE/'hud_src/combat.h')==active['combat']
    assert (STAGE/'hud_src/combat.h').read_text()==instrument((ACTIVE/'hud_src/combat.h').read_text())
    for path in ['hud_src/hud.c','hud_src/build.sh',MODULE/'frontier.bin',MODULE/'circular.frag',MODULE/'circular.vert',MODULE/'textures.comp','engine_modules/enabled.txt']:
        assert digest(STAGE/path)==digest(ACTIVE/path),path
    dll=STAGE/MODULE/'CircularHUD.dll'
    assert digest(dll)==digest(STAGE/'hud_src/CircularHUD.dll')
    data=dll.read_bytes()
    for tag in [b'[duet-contact]',b'[echo-live]',b'[flight-retry]',b'[ground-echo]']:assert tag in data
    for tag in [b'[echo-shadow]',b'[duet-stall]',b'[test-delay]']:assert tag not in data
    return dict(release=active,source=digest(HERE/'build_tandem.py'),trace=dict(combat=digest(STAGE/'hud_src/combat.h'),hud=digest(dll)),
                scope='Installed movement and damage rules with two additional log statements. No simulated stalls or copied position history.')


if __name__=='__main__':
    src=STAGE/'hud_src'
    assert not (ROOT/'tandem0/pid.txt').exists() and not (ARCHIVE/'Build.json').exists()
    (src/'combat.h').write_text(instrument((ACTIVE/'hud_src/combat.h').read_text()))
    subprocess.run(['wsl.exe','--cd',str(src),'--exec','bash','build.sh','./CircularHUD.dll'],check=True)
    shutil.copy2(src/'CircularHUD.dll',STAGE/MODULE/'CircularHUD.dll')
    result=check()
    (ARCHIVE/'Build.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
