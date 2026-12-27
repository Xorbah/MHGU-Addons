"""Validate the assembled two-seat trial against replay inputs and the original archives."""
from pathlib import Path
from hashlib import sha256
import json
from build_duet import HERE, ROOT, BASE, MODULE, digest
from build_tandem import instrument
from verify_pond import ART
import verify_summit, crest_gate, valley_pause, ridge_west, ridge_valley

OUT = BASE/'Ridgeway'


def load(name):
    return json.loads((OUT/name).read_text())


def check():
    code=(ROOT/'frontier-night/hud_src/combat.h').read_text()
    for folder,fn in [('summit',verify_summit.integrate),('ridgeway',crest_gate.integrate),
                      ('highvalley',lambda x:ridge_valley.integrate(ridge_west.integrate(valley_pause.integrate(x))))]:
        code=fn(code)
        assert code==(ROOT/(folder+'-release')/'hud_src/combat.h').read_text()
    compiled=load('Valley/Build.json')
    for file,expected in compiled['source'].items():
        assert digest(HERE/file)==expected, file
    assert sha256(code.encode()).hexdigest()==load('Replay/Valley.json')['assembled_lf_sha256']
    for name,text in [('test',instrument(code)),('release',code)]:
        home=ROOT/('highvalley-'+name)
        dll=home/MODULE/'CircularHUD.dll'
        assert compiled[name]['hud']==digest(dll)==digest(home/'hud_src/CircularHUD.dll')
        assert compiled[name]['combat']==digest(home/'hud_src/combat.h')
        assert text==(home/'hud_src/combat.h').read_text()
        raw=dll.read_bytes()
        for token in (b'[flight-lift]',b'[flight-retry]',b'[ground-echo]',b'[valley-resume]',b'[crest-air]'):
            assert token in raw
        for token in (b'[echo-live]',b'[duet-contact]'):
            assert (token in raw)==(name=='test')
        for token in (b'[echo-shadow]',b'[duet-stall]',b'[test-delay]'):
            assert token not in raw
        for file in ('frontier.bin','circular.frag','circular.vert','textures.comp'):
            assert digest(home/MODULE/file)==digest(ROOT/'frontier-night'/MODULE/file)
    trail = load('Eaves.json')
    camp = load('../Summit/Camp.json')
    assert camp['source']==digest(ROOT/'pond-night'/ART)
    assert camp['stage']==trail['source']==digest(ROOT/'summit-night'/ART)
    assert trail['stage']==digest(ROOT/'eaves-night'/ART)
    for file,expected in trail['unchanged_files'].items():
        assert digest(ROOT/'eaves-night'/file)==expected==digest(ROOT/'summit-night'/file)
    arbor = load('Arbor.json')
    assert arbor['source']==trail['stage'] and arbor['stage']==digest(ROOT/'arbor-night'/ART)
    assert arbor['unchanged_entries']==trail['unchanged_entries']==604
    for file,expected in arbor['unchanged_files'].items():
        assert digest(ROOT/'arbor-night'/file)==expected==digest(ROOT/'eaves-night'/file)
    archived=BASE/'Cairn/PreviousLauncher.ps1.txt'
    launcher=archived if archived.is_file() else HERE.parent/'Start-Field.ps1'
    if archived.is_file():
        assert digest(archived)=='941c2ec8e6f663d9e96cb6803e1de45ae2196a1f65e0d3c5d1de3194aca29d05'
    script=launcher.read_text()
    for path in (r'arbor-night\mods',r'highvalley-release\engine_modules'):
        assert script.count(path)==1
        assert "if ($LocalCorrection) { Join-Path $lab '"+path+"' }" in script
    for sha in (compiled['release']['hud'],arbor['stage']):
        assert sha.upper() in script
    return dict(scope='Local 30 FPS night pair only. Only the diagnostic Ridgeway build completed the paired hunt.',
                launcher=digest(launcher),release=compiled['release'],stage=arbor['stage'],
                paired_trace=load('Build.json')['test'],paired_stage=camp['stage'],
                original_night=digest(ROOT/'frontier-night'/MODULE/'CircularHUD.dll'),
                original_day=digest(ROOT/'frontier'/MODULE/'CircularHUD.dll'))



def historical():
    """Re-run the archived ground and departure fixtures with the installed policy."""
    import verify_echo
    path=ROOT/'highvalley-release/hud_src/combat.h'
    release=path.read_text()
    assert (HERE/'echo.h').read_text().strip() in release
    for name,result in [('EarlierFlights',verify_summit.replay(release=release)),
                        ('EarlierGround',verify_echo.replay(BASE/'Settle/Reef'))]:
        result['release_source_sha256']=digest(path)
        result['evidence']='Historical inputs replayed offline. No live claim.'
        (OUT/'Replay'/(name+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--historical',action='store_true')
    args=parser.parse_args()
    result=check()
    if args.historical:historical()
    (OUT/'Installed.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
