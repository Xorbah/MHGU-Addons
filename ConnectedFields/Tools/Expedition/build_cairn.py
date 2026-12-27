"""Build isolated night HUDs which ignore part damage on already-dead targets."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from build_duet import BASE, HERE, MODULE, ROOT, digest

OUT=BASE/'Cairn/Terminal'
PRIOR=BASE/'Ridgeway/Valley/Build.json'
TYPES=('test','release')
COMBAT=Path('hud_src/combat.h')
DLL=MODULE/'CircularHUD.dll'
LOCAL=Path('hud_src/CircularHUD.dll')

GUARD=r'''/* Gate only the Expedition HUD. A valid zero must precede the native
   callback. A killing hit is still eligible even when it leaves zero HP.
   Late reports start inside hitsync, before its first aggro notification. */
static bool terminal_before(uint32_t en,uint32_t info){
    uint32_t hp;
    uint16_t id;
    return pair_mode && en && info && guest(info+0x370,&hp,sizeof hp) && hp==0 &&
        (word(en+0x1054)&255)==1 && guest(info+0x1b6,&id,sizeof id) && id<10000 &&
        local_quest() && field_link();
}
'''


def integrate(code):
    def change(old,new):
        nonlocal code
        if code.count(old)!=1:
            raise ValueError(f'Unexpected callback structure for {old!r}')
        code=code.replace(old,new)
    if 'terminal_before(' in code:
        raise ValueError('Already guarded')
    hit='static void observe_hit(GuestCpu *cpu){'
    change(hit,GUARD+hit)
    change('    call_next(cpu,HIT);\n    if(word(en+0x1428)!=info)return;',
           '    bool dead=terminal_before(en,info);\n    call_next(cpu,HIT);\n    if(word(en+0x1428)!=info)return;')
    change('    emit_hit(en,info,amount,who?', '    if(!dead)emit_hit(en,info,amount,who?')
    change('int16_t parts[8];} Pending;', 'int16_t parts[8];bool dead;} Pending;')
    change('    native_apply(cpu);',
           '    if(pending_report)p.dead=terminal_before(p.en,p.info);\n    native_apply(cpu);')
    change('            emit_hit(p->en,p->info,amount,1,"report");',
           '            if(!p->dead)emit_hit(p->en,p->info,amount,1,"report");')
    change('    call_next(cpu,BLAST);',
           '    bool dead=valid&&terminal_before(en,info);\n    call_next(cpu,BLAST);')
    # Delta also advances the part baseline for pending reports. Never skip it.
    change('        emit_hit(en,info,delta(info,before),2,"blast");',
           '        int amount=delta(info,before);\n        if(!dead)emit_hit(en,info,amount,2,"blast");')
    return code


def unchanged(previous,home):
    files=lambda tree:{p.relative_to(tree) for p in tree.rglob('*') if p.is_file()}
    assert files(previous)==files(home)
    same={p.as_posix():digest(previous/p) for p in sorted(files(previous)-{COMBAT,DLL,LOCAL})}
    assert same and all(digest(home/p)==value for p,value in same.items())
    return same


def compile_pair():
    if not __debug__:
        raise RuntimeError('Verification requires active assertions')
    baseline=json.loads(PRIOR.read_text())
    homes={k:ROOT/('cairn-'+k) for k in TYPES}
    if (OUT/'Build.json').exists() or any(p.exists() for p in homes.values()):
        raise FileExistsError('Refusing to replace an existing Cairn build')
    result=dict(source=digest(HERE/'build_cairn.py'),prior=digest(PRIOR),
                scope='Display-only guard in paired connected quest 10106 for loaded '
                      'large actors in room 1 with a successful zero HP read before the '
                      'weapon, blast or owner hitsync apply callback.')
    with TemporaryDirectory(dir=ROOT) as scratch:
        for kind in TYPES:
            old=ROOT/('highvalley-'+kind)
            assert digest(old/COMBAT)==baseline[kind]['combat']
            assert digest(old/DLL)==digest(old/LOCAL)==baseline[kind]['hud']
            home=Path(scratch)/homes[kind].name
            shutil.copytree(old,home)
            patched=integrate((old/COMBAT).read_text())
            (home/COMBAT).write_text(patched)
            subprocess.run(['wsl.exe','--cd',str(home/'hud_src'),'--exec','bash',
                            'build.sh','./CircularHUD.dll'],check=True)
            shutil.copy2(home/LOCAL,home/DLL)
            raw=(home/DLL).read_bytes()
            assert raw[:2]==b'MZ' and digest(home/DLL)==digest(home/LOCAL)!=baseline[kind]['hud']
            for token in (b'[duet-contact]',b'[echo-live]'):
                assert (token in raw)==(kind=='test')
            assert all(token in raw for token in (b'[flight-retry]',b'[valley-resume]',b'[ground-echo]'))
            assert not any(token in raw for token in (b'[duet-stall]',b'[echo-shadow]',b'[test-delay]'))
            result[kind]=dict(hud=digest(home/DLL),combat=digest(home/COMBAT),
                              baseline=baseline[kind],unchanged=unchanged(old,home))
            print(kind,result[kind]['hud'],result[kind]['combat'],flush=True)
        for kind in TYPES:
            (Path(scratch)/homes[kind].name).rename(homes[kind])
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'Build.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    return result


if __name__=='__main__':
    compile_pair()
