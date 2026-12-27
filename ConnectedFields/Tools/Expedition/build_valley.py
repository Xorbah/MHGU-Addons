"""Build separate live trace and release HUDs from the checked night trial."""
import json, shutil, subprocess
from build_duet import BASE, ROOT, MODULE, digest, HERE
from build_tandem import instrument
ACTIVE = ROOT/'ridgeway-release'
from valley_pause import integrate as valley
from ridge_west import integrate as west
from ridge_valley import integrate as descent

OUT = BASE/'Ridgeway'/'Valley'
BASELINE = json.loads((BASE/'Ridgeway/Build.json').read_text())['release']


def compile_pair():
    OUT.mkdir(exist_ok=True)
    assert not (ROOT/'highvalley0/pid.txt').exists() and not (OUT/'Build.json').exists()
    assert digest(ACTIVE/'hud_src/combat.h') == BASELINE['combat']
    assert digest(ACTIVE/MODULE/'CircularHUD.dll') == BASELINE['hud']
    release = descent(west(valley((ACTIVE/'hud_src/combat.h').read_text())))
    assert 'FieldSample prior_lift' in release and 'valley_resume(&trip' in release
    result = dict(baseline=BASELINE, source={k:digest(HERE/k) for k in
                  ('summit.h','crest_gate.py','crest_gate.h','ridge_valley.py','ridge_west.h','ridge_west.py','build_valley.py','valley_pause.h','valley_pause.py','arrivals.h','ascent.h','echo.h','build_tandem.py')})
    for kind,code in [('test',instrument(release)),('release',release)]:
        home = ROOT/('highvalley-'+kind)
        src = home/'hud_src'
        if not home.exists():
            for name in ('hud_src','engine_modules'):
                shutil.copytree(ACTIVE/name,home/name)
        (src/'combat.h').write_text(code)
        subprocess.run(['wsl.exe','--cd',str(src),'--exec','bash','build.sh','./CircularHUD.dll'],check=True)
        dll = src/'CircularHUD.dll'
        raw = dll.read_bytes()
        assert b'[valley-resume]' in raw and b'[crest-air]' in raw and b'[flight-retry]' in raw and b'[flight-lift]' in raw and b'[ground-echo]' in raw
        for token in (b'[duet-contact]',b'[echo-live]'):
            assert (token in raw)==(kind=='test')
        assert not any(token in raw for token in (b'[echo-shadow]',b'[duet-stall]',b'[test-delay]'))
        assert digest(dll)!=BASELINE['hud']
        shutil.copy2(dll,home/MODULE/dll.name)
        result[kind]=dict(hud=digest(dll),combat=digest(src/'combat.h'))
        print(kind,result[kind],flush=True)
    (OUT/'Build.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    compile_pair()
